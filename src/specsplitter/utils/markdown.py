# markdown.py
"""
Utility functions for rendering Markdown from structured data.
"""

from typing import Dict, List


def render_table_markdown(table: Dict, *, include_references: bool = False) -> str:
    """Render a table dictionary as Markdown."""
    headers = table.get('headers', [])
    rows = table.get('rows', [])
    
    if not headers and not rows:
        return ""
    
    markdown = ""
    
    # Render header row
    if headers:
        markdown += "| " + " | ".join(header or "" for header in headers) + " |\n"
        markdown += "| " + " | ".join(["---"] * len(headers)) + " |\n"
    
    # Render data rows
    for row in rows:
        # Pad row to match header length if needed
        data = row[:len(headers)] + [""] * (len(headers) - len(row)) if headers else row
        markdown += "| " + " | ".join(str(cell or "") for cell in data) + " |\n"
    
    # Optionally include references
    if include_references:
        references = table.get("references", [])
        if references:
            # Deduplicate references
            seen_keys = set()
            unique_references = []
            for reference in references:
                key = (
                    reference.get("ref_type"),
                    (reference.get("clause") or "").strip(),
                    (reference.get("document") or "").strip()
                )
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                unique_references.append(reference)
            
            if unique_references:
                markdown += "\n_References under this table:_\n"
            for index, reference in enumerate(unique_references, 1):
                reference_type = "Clause" if reference.get("ref_type") == "clause" else "Document"
                clause = (reference.get('clause') or "").strip()
                clause_markdown = f"`{clause}`" if clause else "`-`"
                document = (reference.get('document') or "").strip()
                document_markdown = f"`{document}`" if document else "`-`"
                context = (reference.get("context") or "").strip().replace("\n", " ")
                
                markdown += f"  {index}. **{reference_type}** | clause: {clause_markdown} | document: {document_markdown}\n"
                if context:
                    markdown += f"     - _\"{context}\"_\n"
    
    return markdown.rstrip()

