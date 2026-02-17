# constraints.py
"""
CLI for generating validity constraints from specification documents.
"""

import json
import sys
from pathlib import Path

from specsplitter.output.constraints import generate_constraints


def main() -> None:
    """Main entry point for the constraints generation CLI."""
    import argparse

    argument_parser = argparse.ArgumentParser(
        description="Generate validity constraints from a DOCX specification file using LLM"
    )
    argument_parser.add_argument("docx", help="Path to DOCX file")
    argument_parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Output file path (default: stdout or constraints_output.json)",
    )
    argument_parser.add_argument(
        "--api-key",
        default=None,
        help="OpenAI API key (default: from OPENAI_API_KEY env var or .env file)",
    )
    argument_parser.add_argument(
        "--model",
        default="gpt-4",
        help="OpenAI model to use (default: gpt-4)",
    )
    argument_parser.add_argument(
        "--test-case-format",
        default="specs/test_input_format.json",
        help="Path to test case format JSON file (default: specs/test_input_format.json)",
    )
    argument_parser.add_argument(
        "--max-chunk-size",
        type=int,
        default=50000,
        help="Maximum chunk size in characters (default: 50000)",
    )
    argument_parser.add_argument(
        "--requests-per-minute",
        type=int,
        default=50,
        help="Rate limit for API requests per minute (default: 50)",
    )
    argument_parser.add_argument(
        "--delay",
        type=float,
        default=1.2,
        help="Delay in seconds between requests (default: 1.2)",
    )
    argument_parser.add_argument(
        "--format",
        choices=["json", "text"],
        default="json",
        help="Output format: json or text (default: json)",
    )
    args = argument_parser.parse_args()

    # Validate DOCX file exists
    docx_path = Path(args.docx)
    if not docx_path.exists():
        print(f"Error: DOCX file not found: {docx_path}", file=sys.stderr)
        sys.exit(1)

    # Validate test case format file exists
    test_case_format_path = Path(args.test_case_format)
    if not test_case_format_path.exists():
        print(f"Error: Test case format file not found: {test_case_format_path}", file=sys.stderr)
        sys.exit(1)

    try:
        print(f"Generating constraints from {docx_path}...")
        print(f"Model: {args.model}")
        print(f"Max chunk size: {args.max_chunk_size:,} characters")
        print(f"Rate limit: {args.requests_per_minute} requests/minute")
        print(f"Delay between requests: {args.delay} seconds\n")

        constraints = generate_constraints(
            docx_path=str(docx_path),
            api_key=args.api_key,
            model=args.model,
            test_case_format_path=str(test_case_format_path),
            max_chunk_size=args.max_chunk_size,
            requests_per_minute=args.requests_per_minute,
            delay_between_requests=args.delay,
        )

        # Format output
        if args.format == "json":
            output_data = [
                {"keywords": keywords, "sentence": sentence}
                for keywords, sentence in constraints
            ]
            output_text = json.dumps(output_data, indent=2, ensure_ascii=False)
        else:
            # Text format
            output_lines = []
            for i, (keywords, sentence) in enumerate(constraints, 1):
                output_lines.append(f"Constraint {i}:")
                output_lines.append(f"  Keywords: {keywords}")
                output_lines.append(f"  Sentence: {sentence}")
                output_lines.append("")
            output_text = "\n".join(output_lines)

        # Write output
        if args.output:
            output_path = Path(args.output)
            output_path.write_text(output_text, encoding="utf-8")
            print(f"\n✓ Constraints saved to {output_path}")
            print(f"  Total constraints: {len(constraints)}")
        else:
            # Write to stdout
            sys.stdout.write(output_text)
            if args.format == "text":
                print(f"\n\nTotal constraints: {len(constraints)}")

    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        print("\nMake sure you have set OPENAI_API_KEY in your .env file or environment.", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nInterrupted by user", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

