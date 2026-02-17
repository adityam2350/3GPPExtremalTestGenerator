# test_smoke.py
"""
Smoke test to verify the basic pipeline works.
"""

import sys
from pathlib import Path

# Add src to path for testing
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))

from specsplitter.config.settings import DEFAULTS, IngestConfig
from specsplitter.ingest.docx_parser import parse_docx
from specsplitter.normalize.models import Section
from specsplitter.output.keyword_matcher import KeywordMatcher


def test_parse_docx() -> None:
    """Test that we can parse a DOCX file."""
    docx_path = project_root / "data" / "NRF-spec.docx"
    
    if not docx_path.exists():
        print(f"SKIP: Test file not found at {docx_path}")
        return
    
    config = DEFAULTS.ingest
    root_sections = parse_docx(str(docx_path), config)
    
    assert isinstance(root_sections, dict), "root_sections should be a dict"
    assert len(root_sections) > 0, "Should have at least one root section"
    
    # Check that sections have the expected structure
    for section in root_sections.values():
        assert isinstance(section, Section), "Each section should be a Section instance"
        assert hasattr(section, "number"), "Section should have a number"
        assert hasattr(section, "title"), "Section should have a title"
        assert hasattr(section, "text"), "Section should have text"
        assert hasattr(section, "subsections"), "Section should have subsections"
    
    print("✓ DOCX parsing works correctly")


def test_keyword_matching() -> None:
    """Test that keyword matching works."""
    docx_path = project_root / "data" / "NRF-spec.docx"
    
    if not docx_path.exists():
        print(f"SKIP: Test file not found at {docx_path}")
        return
    
    config = DEFAULTS.ingest
    root_sections = parse_docx(str(docx_path), config)
    
    matcher = KeywordMatcher(root_sections)
    result = matcher.build_context_markdown("registration", max_title_hits=5, max_non_title_hits=5)
    
    assert isinstance(result, str), "Result should be a string"
    assert len(result) > 0, "Result should not be empty"
    assert "registration" in result.lower(), "Result should contain the keyword"
    
    print("✓ Keyword matching works correctly")


def main() -> None:
    """Run all smoke tests."""
    print("Running smoke tests...\n")
    
    try:
        test_parse_docx()
        test_keyword_matching()
        print("\n✓ All smoke tests passed!")
    except AssertionError as e:
        print(f"\n✗ Test failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

