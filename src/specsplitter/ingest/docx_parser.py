# docx_parser.py
"""
DOCX parser for 3GPP-style specification documents.
"""

import re
from typing import Any, Dict, List, Optional

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from specsplitter.config.settings import IngestConfig
from specsplitter.normalize.models import Reference, Section


def parse_docx(docx_path: str, parsing_config: IngestConfig) -> Dict[str, Section]:
    """Parse a DOCX file and return a dictionary of root sections."""
    parser = DocxParser(parsing_config)
    return parser.parse(docx_path)


class DocxParser:
    """Parses DOCX documents into a hierarchical section structure."""

    def __init__(self, config: IngestConfig) -> None:
        """Initialize the parser with configuration."""
        self.config: IngestConfig = config
        self.root_sections: Dict[str, Section] = {}
        self.current_section: Optional[Section] = None
        self.parsing_enabled: bool = config.start_section is None
        self.section_pattern: re.Pattern = re.compile(config.section_header_regex)
        self.reference_patterns: Dict[str, List[re.Pattern]] = self._build_reference_patterns()

    def parse(self, docx_path: str) -> Dict[str, Section]:
        """Parse the DOCX file and return root sections."""
        document = Document(docx_path)
        for element in document.element.body:
            if element.tag.endswith("p"):
                self._process_paragraph(Paragraph(element, document))
            elif element.tag.endswith("tbl") and self.config.include_tables:
                self._process_table(Table(element, document))
        return self.root_sections

    def _build_reference_patterns(self) -> Dict[str, List[re.Pattern]]:
        """Build regex patterns for extracting references from text."""
        return {
            "document_with_clause": [
                re.compile(
                    r"\b(?:clause|subclause|section)\s+(\d+(?:\.\d+)*)\s+of\s+((?:3GPP\s+)?TS\s+\d+\.\d+(?:\s*\[\d+\])?)",
                    re.IGNORECASE,
                ),
                re.compile(
                    r"\b(\d+(?:\.\d+)*)\s+of\s+((?:3GPP\s+)?TS\s+\d+\.\d+(?:\s*\[\d+\])?)",
                    re.IGNORECASE,
                ),
            ],
            "document": [
                re.compile(r"\b((?:3GPP\s+)?TS\s+\d+\.\d+(?:\s*\[\d+\])?)", re.IGNORECASE),
                re.compile(r"\b(RFC\s+\d+)", re.IGNORECASE),
                re.compile(r"\b(ITU-T\s+[A-Z]\.\d+)", re.IGNORECASE),
            ],
            "clause": [
                re.compile(r"\b(?:clause|subclause|section)\s+(\d+(?:\.\d+)*)", re.IGNORECASE),
                re.compile(r"\b(\d+(?:\.\d+){2,})\b"),
            ],
        }

    def _process_paragraph(self, paragraph: Paragraph) -> None:
        """Process a paragraph element, extracting sections or adding text to current section."""
        text = paragraph.text.strip()
        if not text:
            return

        section_match = self.section_pattern.match(text)
        if section_match and self._is_section_header(paragraph):
            section_number = section_match.group(1)
            section_title = section_match.group(2).strip()
            if self._should_parse_section(section_number, section_title):
                self.parsing_enabled = True
                self._create_section(section_number, section_title, text)
            else:
                self._update_parsing_state(section_number)
        else:
            if self.parsing_enabled and self.current_section and not self._is_figure_caption(text):
                self.current_section.text.append(text)
                references = self._extract_references(text, context=text)
                self.current_section.references.extend(references)

    def _process_table(self, table: Table) -> None:
        """Process a table element, extracting headers, rows, and references."""
        if not self.parsing_enabled or not self.current_section:
            return

        table_data: Dict[str, Any] = {"headers": [], "rows": [], "references": []}
        if table.rows:
            header_row = table.rows[0]
            table_data["headers"] = [cell.text.strip() for cell in header_row.cells]

            for row in table.rows[1:]:
                row_data = [cell.text.strip() for cell in row.cells]
                table_data["rows"].append(row_data)

                row_context = "  ".join(row_data)
                references = self._extract_references(" ".join(row_data), context=row_context)
                for ref in references:
                    table_data["references"].append({
                        "ref_type": ref.ref_type,
                        "clause": ref.clause,
                        "document": ref.document,
                        "context": ref.context,
                    })

        self.current_section.tables.append(table_data)

    def _should_parse_section(self, section_number: str, section_title: str) -> bool:
        """Determine if a section should be parsed based on configuration."""
        if self.config.exclude_toc and ("contents" in section_title.lower() or "table of contents" in section_title.lower()):
            return False
        if self.config.exclude_appendix and (section_title.lower().startswith("appendix") or section_number.upper().startswith("A")):
            return False

        if self.config.start_section or self.config.end_section:
            try:
                if self.config.start_section and self._compare_sections(section_number, self.config.start_section) < 0:
                    return False
                if self.config.end_section and self._compare_sections(section_number, self.config.end_section) > 0:
                    return False
            except (ValueError, IndexError):
                if section_number and section_number[0].isalpha():
                    return not self.config.exclude_appendix
        return True

    def _compare_sections(self, section_number_1: str, section_number_2: str) -> int:
        """Compare two section numbers, returning -1, 0, or 1."""
        def parse_section_number(section_num: str) -> List[int]:
            """Parse a section number string into a list of integers."""
            return [int(part) for part in section_num.split(".")]

        parsed_1 = parse_section_number(section_number_1)
        parsed_2 = parse_section_number(section_number_2)
        max_length = max(len(parsed_1), len(parsed_2))
        
        for i in range(max_length):
            value_1 = parsed_1[i] if i < len(parsed_1) else 0
            value_2 = parsed_2[i] if i < len(parsed_2) else 0
            if value_1 < value_2:
                return -1
            if value_1 > value_2:
                return 1
        return 0

    def _update_parsing_state(self, section_number: str) -> None:
        """Update parsing state based on section number boundaries."""
        try:
            if self.config.start_section and self._compare_sections(section_number, self.config.start_section) < 0:
                self.parsing_enabled = False
            elif self.config.end_section and self._compare_sections(section_number, self.config.end_section) > 0:
                self.parsing_enabled = False
        except (ValueError, IndexError):
            pass

    def _create_section(self, section_number: str, section_title: str, full_title: str) -> None:
        """Create a new section and add it to the section tree."""
        level = len(section_number.split("."))
        new_section = Section(
            number=section_number,
            title=section_title,
            full_title=full_title,
            level=level
        )
        parent_section = self._find_parent_section(section_number)
        if parent_section:
            new_section.parent = parent_section
            parent_section.subsections[section_number] = new_section
        else:
            self.root_sections[section_number] = new_section
        self.current_section = new_section

    def _find_parent_section(self, section_number: str) -> Optional[Section]:
        """Find the parent section for a given section number."""
        parts = section_number.split(".")
        if len(parts) <= 1:
            return None
        parent_number = ".".join(parts[:-1])
        return self._find_section_by_number(parent_number)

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

    def _is_section_header(self, paragraph: Paragraph) -> bool:
        """Determine if a paragraph is a section header based on styling."""
        if paragraph.style and paragraph.style.name and paragraph.style.name.startswith("Heading"):
            return True
        if paragraph.runs:
            bold_char_count = 0
            total_char_count = 0
            for run in paragraph.runs:
                if run.text.strip():
                    total_char_count += len(run.text)
                    if getattr(run, "bold", False):
                        bold_char_count += len(run.text)
            if total_char_count > 0 and bold_char_count / total_char_count > 0.5:
                return True
        return False

    def _is_figure_caption(self, text: str) -> bool:
        """Check if text is a figure or table caption."""
        caption_patterns = [r"^Figure\s+\d+", r"^Table\s+\d+", r"Figure\s+\d+\.\d+"]
        for pattern in caption_patterns:
            if re.match(pattern, text, re.IGNORECASE):
                return True
        return False

    def _extract_references(self, text: str, context: Optional[str] = None) -> List[Reference]:
        """Extract references from text using regex patterns."""
        reference_context = context or text
        references: List[Reference] = []
        consumed_positions: set[int] = set()

        for pattern in self.reference_patterns["document_with_clause"]:
            for match in pattern.finditer(text):
                references.append(Reference("clause", match.group(1), match.group(2), reference_context))
                consumed_positions.update(range(match.start(), match.end()))

        for pattern in self.reference_patterns["document"]:
            for match in pattern.finditer(text):
                if any(pos in consumed_positions for pos in range(match.start(), match.end())):
                    continue
                references.append(Reference("document", None, match.group(1), reference_context))
                consumed_positions.update(range(match.start(), match.end()))

        for pattern in self.reference_patterns["clause"]:
            for match in pattern.finditer(text):
                if any(pos in consumed_positions for pos in range(match.start(), match.end())):
                    continue
                references.append(Reference("clause", match.group(1), None, reference_context))

        return references

