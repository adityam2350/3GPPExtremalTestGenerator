# keyword_matcher.py
"""
Keyword matcher and Markdown generator for specification sections.
"""

from typing import Dict, List, Optional, Set, Tuple

from specsplitter.normalize.models import Section
from specsplitter.utils.sorting import numeric_sort_key


class KeywordMatcher:
    """Finds keyword matches in sections and generates Markdown context."""

    def __init__(self, root_sections: Dict[str, Section]) -> None:
        """Initialize the matcher with root sections."""
        self.root_sections: Dict[str, Section] = root_sections
        self._section_cache: Optional[List[Section]] = None

    def build_context_markdown(
        self,
        keyword: str,
        max_title_hits: int = 50,
        max_non_title_hits: int = 50,
        resolve_local_refs: bool = True,
        recursive_ref_resolution: bool = True,
    ) -> str:
        """Build a Markdown context document for the given keyword."""
        keyword_lower = keyword.lower()
        all_sections = self._get_all_sections()

        title_matches = self._find_title_matches(all_sections, keyword_lower, max_title_hits)
        pruned_title_matches = self._prune_ancestor_sections(title_matches)
        included_section_numbers = self._collect_subtree_numbers(pruned_title_matches)
        paragraph_matches = self._find_paragraph_matches(
            all_sections, keyword_lower, included_section_numbers, max_non_title_hits
        )

        return self._render_markdown(
            keyword,
            pruned_title_matches,
            paragraph_matches,
            resolve_local_refs,
            recursive_ref_resolution,
        )

    def _get_all_sections(self) -> List[Section]:
        """Get a flat list of all sections in the document."""
        if self._section_cache is not None:
            return self._section_cache

        all_sections: List[Section] = []

        def collect_sections(section_dict: Dict[str, Section]) -> None:
            """Recursively collect all sections."""
            for section in section_dict.values():
                all_sections.append(section)
                collect_sections(section.subsections)

        collect_sections(self.root_sections)
        self._section_cache = all_sections
        return all_sections

    def _find_title_matches(self, all_sections: List[Section], keyword_lower: str, max_hits: int) -> List[Section]:
        """Find sections where the keyword appears in the title."""
        title_matches = [section for section in all_sections if keyword_lower in section.title.lower()]
        title_matches.sort(
            key=lambda section: "\n".join([section.title] + section.text).lower().count(keyword_lower),
            reverse=True,
        )
        return title_matches[:max_hits] if max_hits else title_matches

    def _prune_ancestor_sections(self, sections: List[Section]) -> List[Section]:
        """Remove sections that are ancestors of other sections in the list."""
        def is_ancestor(ancestor_number: str, descendant_number: str) -> bool:
            """Check if one section number is an ancestor of another."""
            return descendant_number.startswith(ancestor_number + ".")

        sorted_sections = sorted(sections, key=lambda section: numeric_sort_key(section.number))
        kept_sections: List[Section] = []
        for section in sorted_sections:
            if any(is_ancestor(kept.number, section.number) for kept in kept_sections):
                continue
            kept_sections.append(section)
        return kept_sections

    def _collect_subtree_numbers(self, sections: List[Section]) -> Set[str]:
        """Collect all section numbers in the subtrees of the given sections."""
        included_numbers: Set[str] = set()

        def collect_numbers(section: Section) -> None:
            """Recursively collect section numbers from a subtree."""
            included_numbers.add(section.number)
            for subsection in section.subsections.values():
                collect_numbers(subsection)

        for section in sections:
            collect_numbers(section)
        return included_numbers

    def _find_paragraph_matches(
        self,
        all_sections: List[Section],
        keyword_lower: str,
        excluded_section_numbers: Set[str],
        max_hits: int,
    ) -> List[Tuple[Section, str]]:
        """Find paragraphs containing the keyword, excluding already included sections."""
        paragraph_matches: List[Tuple[Section, str]] = []
        for section in all_sections:
            if section.number in excluded_section_numbers:
                continue
            for paragraph in section.text:
                if keyword_lower in paragraph.lower():
                    paragraph_matches.append((section, paragraph))
        paragraph_matches.sort(
            key=lambda match: match[1].lower().count(keyword_lower),
            reverse=True,
        )
        return paragraph_matches[:max_hits] if max_hits else paragraph_matches

    def _render_markdown(
        self,
        keyword: str,
        title_matches: List[Section],
        paragraph_matches: List[Tuple[Section, str]],
        resolve_local_refs: bool,
        recursive_ref_resolution: bool,
    ) -> str:
        """Render the complete Markdown document."""
        markdown_generator = MarkdownGenerator(
            self.root_sections,
            resolve_local_refs,
            recursive_ref_resolution,
        )
        return markdown_generator.generate(keyword, title_matches, paragraph_matches)


class MarkdownGenerator:
    """Generates Markdown from sections and matches."""

    def __init__(
        self,
        root_sections: Dict[str, Section],
        resolve_local_refs: bool,
        recursive_ref_resolution: bool,
    ) -> None:
        """Initialize the generator with root sections and resolution settings."""
        self.root_sections: Dict[str, Section] = root_sections
        self.resolve_local_refs: bool = resolve_local_refs
        self.recursive_ref_resolution: bool = recursive_ref_resolution
        self.resolved_cache: Dict[str, str] = {}
        self.resolving_stack: Set[str] = set()

    def generate(
        self,
        keyword: str,
        title_matches: List[Section],
        paragraph_matches: List[Tuple[Section, str]],
    ) -> str:
        """Generate the complete Markdown document."""
        output_lines: List[str] = []
        output_lines.append(f"# Context for `{keyword}`\n")
        output_lines.append("## Matching Sections (title hits)\n")

        if title_matches:
            for section in sorted(title_matches, key=lambda sec: numeric_sort_key(sec.number)):
                section_markdown = self._render_section(section, include_subtree=True)
                output_lines.append(section_markdown)
                output_lines.append("")
        else:
            output_lines.append("_None_\n")

        if paragraph_matches:
            output_lines.append("## Matching Paragraphs (non-title hits)\n")
            paragraphs_by_section: Dict[str, List[str]] = {}
            section_map: Dict[str, Section] = {}
            for section, paragraph in paragraph_matches:
                paragraphs_by_section.setdefault(section.number, []).append(paragraph)
                section_map[section.number] = section
            for section_number in sorted(paragraphs_by_section.keys(), key=numeric_sort_key):
                section = section_map[section_number]
                output_lines.append(f"### From §{section.number} {section.title}\n")
                for paragraph in paragraphs_by_section[section_number]:
                    output_lines.append(paragraph)
                    output_lines.append("")

        return "\n".join(output_lines).rstrip() + "\n"

    def _render_section(self, section: Section, include_subtree: bool = True) -> str:
        """Render a section and optionally its subtree as Markdown."""
        parts: List[str] = [f"### §{section.number} {section.title}\n"]
        for text in section.text:
            parts.append(text)
            parts.append("")
        for table in section.tables:
            table_markdown = self._render_table(table, visited_for_chain=set())
            if table_markdown:
                parts.append(table_markdown)
                parts.append("")
        if include_subtree and section.subsections:
            for subsection_number in sorted(section.subsections.keys(), key=numeric_sort_key):
                subsection_markdown = self._render_section(section.subsections[subsection_number], True)
                parts.append(subsection_markdown)
        return "\n".join(parts)

    def _render_table(self, table: Dict, visited_for_chain: Set[str]) -> str:
        """Render a table as Markdown with optional reference resolution."""
        headers = table.get("headers", [])
        rows = table.get("rows", [])
        if not headers and not rows:
            return ""

        markdown = ""
        if headers:
            markdown += "| " + " | ".join(header or "" for header in headers) + " |\n"
            markdown += "| " + " | ".join(["---"] * len(headers)) + " |\n"
        for row in rows:
            data = row[:len(headers)] + [""] * (len(headers) - len(row)) if headers else row
            markdown += "| " + " | ".join(str(cell or "") for cell in data) + " |\n"

        references = table.get("references", [])
        if references:
            unique_references = self._deduplicate_references(references)
            if unique_references:
                markdown += "\n_References under this table:_\n"
                for index, reference in enumerate(unique_references, 1):
                    markdown += self._render_reference(reference, index, visited_for_chain)
        return markdown

    def _deduplicate_references(self, references: List[Dict]) -> List[Dict]:
        """Remove duplicate references while preserving order."""
        seen_keys: Set[Tuple] = set()
        unique_references: List[Dict] = []
        for reference in references:
            key = (
                reference.get("ref_type"),
                (reference.get("clause") or "").strip(),
                (reference.get("document") or "").strip(),
            )
            if key in seen_keys:
                continue
            seen_keys.add(key)
            unique_references.append(reference)
        return unique_references

    def _render_reference(self, reference: Dict, index: int, visited_for_chain: Set[str]) -> str:
        """Render a single reference with optional clause resolution."""
        reference_type = "Clause" if reference.get("ref_type") == "clause" else "Document"
        clause = (reference.get("clause") or "").strip()
        clause_markdown = f"`{clause}`" if clause else "`-`"
        document = (reference.get("document") or "").strip()
        document_markdown = f"`{document}`" if document else "`-`"
        context = (reference.get("context") or "").strip().replace("\n", " ")

        markdown = f"  {index}. **{reference_type}** | clause: {clause_markdown} | document: {document_markdown}\n"
        if context:
            markdown += f"     - _\"{context}\"_\n"

        if (
            self.resolve_local_refs
            and reference.get("ref_type") == "clause"
            and (not document or document in {"", "-"})
            and clause
        ):
            expanded = self._resolve_clause_recursive(clause, visited_for_chain)
            if expanded:
                markdown += "     - **Resolved (local, full clause)**:\n"
                markdown += "      " + expanded.replace("\n", "\n      ") + "\n"
        return markdown

    def _resolve_clause_recursive(self, clause_number: str, visited_for_chain: Set[str]) -> str:
        """Recursively resolve a clause reference, expanding its content."""
        if clause_number in self.resolving_stack:
            return f"_Circular reference detected; already in stack: §{clause_number}_"

        if clause_number in self.resolved_cache:
            section = self._find_section_by_number(clause_number)
            title = f" {section.title}" if section else ""
            return f"_See earlier expansion of §{clause_number}{title}._"

        section = self._find_section_by_number(clause_number)
        if not section:
            return f"_Could not resolve local clause §{clause_number}_"

        self.resolving_stack.add(clause_number)
        visited_for_chain.add(clause_number)

        markdown = self._render_clause_body(section)

        if self.recursive_ref_resolution:
            child_references = self._collect_local_clause_references(section)
            child_blocks: List[str] = []
            for child_clause_number in child_references:
                if child_clause_number in visited_for_chain:
                    continue
                child_block = self._resolve_clause_recursive(child_clause_number, visited_for_chain)
                if child_block:
                    child_blocks.append(child_block)
            if child_blocks:
                markdown = markdown + "\n\n" + "\n\n".join(child_blocks)

        self.resolving_stack.remove(clause_number)
        self.resolved_cache[clause_number] = markdown
        return markdown

    def _render_clause_body(self, section: Section) -> str:
        """Render the body of a clause section."""
        parts: List[str] = [f"#### §{section.number} {section.title}\n"]
        for text in section.text:
            parts.append(text)
            parts.append("")
        for table in section.tables:
            table_markdown = self._render_table(table, visited_for_chain=set())
            if table_markdown:
                parts.append(table_markdown)
                parts.append("")
        return "\n".join(parts).rstrip()

    def _collect_local_clause_references(self, section: Section) -> List[str]:
        """Collect all local clause references from a section."""
        clause_numbers: List[str] = []
        for reference in section.references:
            if reference.ref_type == "clause" and reference.clause:
                if not reference.document or reference.document.strip() in {"", "-"}:
                    clause_numbers.append(reference.clause.strip())
        for table in section.tables:
            clause_numbers.extend(self._collect_clause_references_from_table(table))
        return self._deduplicate_strings(clause_numbers)

    def _collect_clause_references_from_table(self, table: Dict) -> List[str]:
        """Collect local clause references from a table."""
        clause_numbers: List[str] = []
        for reference in table.get("references", []):
            if reference.get("ref_type") == "clause":
                clause = (reference.get("clause") or "").strip()
                document = (reference.get("document") or "").strip()
                if clause and (not document or document == "-" or "TS" not in document):
                    clause_numbers.append(clause)
        return clause_numbers

    def _deduplicate_strings(self, strings: List[str]) -> List[str]:
        """Remove duplicate strings while preserving order."""
        seen: Set[str] = set()
        unique: List[str] = []
        for string in strings:
            if string not in seen:
                seen.add(string)
                unique.append(string)
        return unique

    def _find_section_by_number(self, section_number: str) -> Optional[Section]:
        """Find a section by its number in the section tree."""
        def search_sections(section_dict: Dict[str, Section]) -> Optional[Section]:
            """Recursively search for a section by number."""
            if section_number in section_dict:
                return section_dict[section_number]
            for section in section_dict.values():
                result = search_sections(section.subsections)
                if result:
                    return result
            return None
        return search_sections(self.root_sections)

