# config.py
"""
Configuration for spec ingestion.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class IngestConfig:
    """Configuration for document ingestion."""
    start_section: Optional[str] = None
    end_section: Optional[str] = None
    section_header_regex: str = r"^(\d+(?:\.\d+)*)\s+(.+)$"
    include_tables: bool = True
    exclude_toc: bool = True
    exclude_appendix: bool = True


@dataclass
class Defaults:
    """Default configuration values."""
    ingest: IngestConfig = field(default_factory=IngestConfig)


DEFAULTS = Defaults()

