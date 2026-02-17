# test_cases.py
"""
CLI for generating test cases from constraints.
"""

import sys
from pathlib import Path

from specsplitter.output.generate_test_cases import generate_test_cases


def main() -> None:
    """Main entry point for the test case generation CLI."""
    import argparse

    argument_parser = argparse.ArgumentParser(
        description="Generate extremal test cases from constraints using LLM"
    )
    argument_parser.add_argument(
        "constraints",
        help="Path to constraints JSON file (output from constraints generation)",
    )
    argument_parser.add_argument(
        "--output",
        "-o",
        default="test_cases_output.json",
        help="Output file path for test cases (default: test_cases_output.json)",
    )
    argument_parser.add_argument(
        "--api-key",
        default=None,
        help="OpenAI API key (default: from OPENAI_API_KEY env var or .env file)",
    )
    argument_parser.add_argument(
        "--model",
        default="gpt-5-mini",
        help="OpenAI model to use (default: gpt-5-mini)",
    )
    argument_parser.add_argument(
        "--test-case-format",
        default="specs/test_input_format.json",
        help="Path to test case format JSON file (default: specs/test_input_format.json)",
    )
    argument_parser.add_argument(
        "--constraints-per-batch",
        type=int,
        default=20,
        help="Number of constraints to process per batch (default: 20)",
    )
    argument_parser.add_argument(
        "--delay",
        type=float,
        default=1.2,
        help="Delay in seconds between requests (default: 1.2)",
    )
    args = argument_parser.parse_args()

    # Validate constraints file exists
    constraints_path = Path(args.constraints)
    if not constraints_path.exists():
        print(f"Error: Constraints file not found: {constraints_path}", file=sys.stderr)
        sys.exit(1)

    # Validate test case format file exists
    test_case_format_path = Path(args.test_case_format)
    if not test_case_format_path.exists():
        print(f"Error: Test case format file not found: {test_case_format_path}", file=sys.stderr)
        sys.exit(1)

    try:
        print(f"Generating test cases from {constraints_path}...")
        print(f"Model: {args.model}")
        print(f"Constraints per batch: {args.constraints_per_batch}")
        print(f"Delay between requests: {args.delay} seconds\n")

        test_cases = generate_test_cases(
            constraints_path=str(constraints_path),
            test_case_format_path=str(test_case_format_path),
            output_path=str(args.output),
            api_key=args.api_key,
            model=args.model,
            constraints_per_batch=args.constraints_per_batch,
            delay_between_requests=args.delay,
        )

        print(f"\n✓ Successfully generated {len(test_cases)} test cases")
        print(f"✓ Saved to {args.output}")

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

