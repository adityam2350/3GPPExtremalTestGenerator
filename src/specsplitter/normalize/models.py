# models.py
"""
Data models for spec ingestion.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Reference:
    """Represents a reference extracted from text."""
    ref_type: str  # "clause" or "document"
    clause: Optional[str] = None
    document: Optional[str] = None
    context: str = ""


@dataclass
class Section:
    """Represents a section in the document."""
    number: str
    title: str
    full_title: str
    level: int
    
    text: List[str] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    references: List[Reference] = field(default_factory=list)
    subsections: Dict[str, 'Section'] = field(default_factory=dict)
    parent: Optional['Section'] = None

