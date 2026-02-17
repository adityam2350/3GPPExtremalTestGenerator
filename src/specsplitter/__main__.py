# __main__.py
"""
Entry point for running specsplitter as a module: python -m specsplitter
"""

import sys

if len(sys.argv) > 1:
    if sys.argv[1] == "constraints":
        # Run constraints CLI
        from specsplitter.cli.constraints import main
        sys.argv = sys.argv[1:]  # Remove 'constraints' from args, keep rest
    elif sys.argv[1] == "test-cases":
        # Run test cases CLI
        from specsplitter.cli.test_cases import main
        sys.argv = sys.argv[1:]  # Remove 'test-cases' from args, keep rest
    else:
        # Run keyword matcher CLI (default)
        from specsplitter.cli.main import main
else:
    # Run keyword matcher CLI (default)
    from specsplitter.cli.main import main

if __name__ == "__main__":
    main()

