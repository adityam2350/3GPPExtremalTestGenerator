# main.py
"""
Main entry point for spec ingestion and keyword matching.
"""

import sys

from specsplitter.config.settings import DEFAULTS, IngestConfig
from specsplitter.ingest.docx_parser import parse_docx
from specsplitter.output.keyword_matcher import KeywordMatcher


def main() -> None:
    """Main entry point for the spec ingestor CLI."""
    import argparse

    argument_parser = argparse.ArgumentParser(
        description="Ingest DOCX and build context Markdown for a keyword"
    )
    argument_parser.add_argument("docx", help="Path to DOCX file")
    argument_parser.add_argument("keyword", help="Keyword / procedure name")
    argument_parser.add_argument("--start", default=DEFAULTS.ingest.start_section, help="Start section number")
    argument_parser.add_argument("--end", default=DEFAULTS.ingest.end_section, help="End section number")
    args = argument_parser.parse_args()

    parsing_config = IngestConfig(start_section=args.start, end_section=args.end)
    root_sections = parse_docx(args.docx, parsing_config)

    matcher = KeywordMatcher(root_sections)
    markdown_output = matcher.build_context_markdown(args.keyword)
    sys.stdout.write(markdown_output)


if __name__ == "__main__":
    main()
