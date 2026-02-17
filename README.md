# SpecSplitter

A Python tool for parsing and analyzing 3GPP Technical Specification (TS) documents, extracting sections, tables, references, generating validity constraints, and creating extremal test cases.

## Overview

SpecSplitter provides a complete pipeline for:
1. **Document Parsing**: Extract structured sections, tables, and references from 3GPP DOCX files
2. **Keyword Search**: Find relevant sections and paragraphs by keyword
3. **Constraint Extraction**: Use LLM to extract input-related validity constraints from specifications
4. **Test Case Generation**: Generate extremal test cases from extracted constraints

## Quickstart

### Installation

```bash
# Install dependencies
pip install python-docx openai python-dotenv

# Install the package in development mode
pip install -e .

# Set up your API key
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

## Tools

### 1. Keyword Matcher

Search for keywords in a DOCX file and output matching sections as Markdown.

**CLI Usage:**
```bash
# Basic usage
python -m specsplitter data/NRF-spec.docx registration

# Or using the CLI directly
python -m specsplitter.cli.main data/NRF-spec.docx registration

# With section range
python -m specsplitter data/NRF-spec.docx registration --start 5.2 --end 5.3
```

**Options:**
- `docx`: Path to DOCX file (required)
- `keyword`: Keyword / procedure name to search for (required)
- `--start`: Start section number (default: from config)
- `--end`: End section number (default: from config)

**What it does:**
- Parses the DOCX file into structured sections
- Finds all sections and paragraphs containing the keyword
- Outputs a Markdown document with matching content

**Python API:**
```python
from specsplitter.ingest.docx_parser import parse_docx
from specsplitter.output.keyword_matcher import KeywordMatcher
from specsplitter.config.settings import IngestConfig

# Parse document
config = IngestConfig(start_section="5.2", end_section="5.3")
root_sections = parse_docx("data/NRF-spec.docx", config)

# Search for keyword
matcher = KeywordMatcher(root_sections)
markdown_output = matcher.build_context_markdown("registration")
print(markdown_output)
```

### 2. Constraints Generator

Extract input-related validity constraints from 3GPP specifications using LLM.

**CLI Usage:**
```bash
# Basic usage (outputs to stdout)
python -m specsplitter constraints data/NRF-spec.docx

# Save to file
python -m specsplitter constraints data/NRF-spec.docx --output constraints.json

# Or using the CLI directly
python -m specsplitter.cli.constraints data/NRF-spec.docx --output constraints.json

# With all options
python -m specsplitter constraints data/NRF-spec.docx \
    --output constraints.json \
    --model gpt-4 \
    --test-case-format specs/test_input_format.json \
    --max-chunk-size 50000 \
    --requests-per-minute 50 \
    --delay 1.2 \
    --format json
```

**Options:**
- `docx`: Path to DOCX file (required)
- `--output`, `-o`: Output file path (default: stdout or `constraints_output.json`)
- `--api-key`: OpenAI API key (default: from `OPENAI_API_KEY` env var or `.env` file)
- `--model`: OpenAI model to use (default: `gpt-4`)
- `--test-case-format`: Path to test case format JSON file (default: `specs/test_input_format.json`)
- `--max-chunk-size`: Maximum chunk size in characters (default: `50000`)
- `--requests-per-minute`: Rate limit for API requests per minute (default: `50`)
- `--delay`: Delay in seconds between requests (default: `1.2`)
- `--format`: Output format: `json` or `text` (default: `json`)

**Output Format:**
The constraints are saved as a JSON array:
```json
[
  {
    "keywords": ["keyword1", "keyword2", "keyword3"],
    "sentence": "The constraint sentence from the specification..."
  },
  ...
]
```

**Features:**
- Adaptive hierarchical chunking strategy (respects document structure)
- Automatic rate limiting and retry logic with exponential backoff
- Handles large documents by intelligently splitting sections
- Removes duplicate constraints automatically

**Python API:**
```python
from specsplitter.output.constraints import generate_constraints

# API key will be loaded from .env file or OPENAI_API_KEY environment variable
constraints = generate_constraints(
    docx_path="data/NRF-spec.docx",
    # api_key="your-key",  # Optional if set in .env
    model="gpt-4",
    test_case_format_path="specs/test_input_format.json",
    max_chunk_size=50000,
    requests_per_minute=50,
    delay_between_requests=1.2
)

for keywords, sentence in constraints:
    print(f"Keywords: {keywords}")
    print(f"Constraint: {sentence}\n")
```

### 3. Test Case Generator

Generate extremal test cases from extracted constraints using LLM.

**CLI Usage:**
```bash
# Basic usage
python -m specsplitter test-cases constraints_output.json

# Or using the CLI directly
python -m specsplitter.cli.test_cases constraints_output.json

# With all options
python -m specsplitter test-cases constraints_output.json \
    --output test_cases.json \
    --model gpt-5-mini \
    --test-case-format specs/test_input_format.json \
    --constraints-per-batch 20 \
    --delay 1.2
```

**Options:**
- `constraints`: Path to constraints JSON file (output from constraints generation) (required)
- `--output`, `-o`: Output file path for test cases (default: `test_cases_output.json`)
- `--api-key`: OpenAI API key (default: from `OPENAI_API_KEY` env var or `.env` file)
- `--model`: OpenAI model to use (default: `gpt-5-mini`)
- `--test-case-format`: Path to test case format JSON file (default: `specs/test_input_format.json`)
- `--constraints-per-batch`: Number of constraints to process per batch (default: `20`)
- `--delay`: Delay in seconds between requests (default: `1.2`)

**Output Format:**
The test cases are saved as a JSON array following the test case format schema, with additional fields:
- `constraint`: The constraint sentence that this test case validates
- `test_id`: Unique identifier for the test case

**Features:**
- Intelligent batching of constraints for efficient processing
- Automatic duplicate removal (both constraints and test cases)
- Unique test ID generation across batches
- Rate limiting with configurable delays
- Retry logic with exponential backoff for API errors
- Progress tracking for each batch

**Python API:**
```python
from specsplitter.output.generate_test_cases import generate_test_cases

# API key will be loaded from .env file or OPENAI_API_KEY environment variable
test_cases = generate_test_cases(
    constraints_path="constraints_output.json",
    test_case_format_path="specs/test_input_format.json",
    output_path="test_cases.json",
    # api_key="your-key",  # Optional if set in .env
    model="gpt-5-mini",
    constraints_per_batch=20,
    delay_between_requests=1.2
)

print(f"Generated {len(test_cases)} test cases")
```

## Complete Workflow

Here's a typical end-to-end workflow:

```bash
# Step 1: Generate constraints from specification
python -m specsplitter constraints data/NRF-spec.docx \
    --output constraints_output.json \
    --model gpt-4

# Step 2: Generate test cases from constraints
python -m specsplitter test-cases constraints_output.json \
    --output test_cases.json \
    --model gpt-5-mini \
    --constraints-per-batch 20

# Step 3: (Optional) Search for specific keywords in the document
python -m specsplitter data/NRF-spec.docx registration \
    --start 5.2 --end 5.3 > registration_context.md
```

## Configuration

### Environment Variables

The tools support loading API keys from environment variables or a `.env` file:

1. **Using `.env` file** (recommended):
   ```bash
   # Create .env file in project root
   echo "OPENAI_API_KEY=your-api-key-here" > .env
   ```

2. **Using environment variable**:
   ```bash
   export OPENAI_API_KEY=your-api-key-here
   ```

3. **Using CLI argument**:
   ```bash
   python -m specsplitter constraints data/NRF-spec.docx --api-key your-api-key-here
   ```

### Entry Points

All tools can be accessed via the unified module entry point:

```bash
# Keyword matcher (default)
python -m specsplitter <docx> <keyword> [options]

# Constraints generator
python -m specsplitter constraints <docx> [options]

# Test case generator
python -m specsplitter test-cases <constraints> [options]
```

Or use the individual CLI modules directly:

```bash
# Keyword matcher
python -m specsplitter.cli.main <docx> <keyword> [options]

# Constraints generator
python -m specsplitter.cli.constraints <docx> [options]

# Test case generator
python -m specsplitter.cli.test_cases <constraints> [options]
```

## Project Structure

```
SpecSplitter/
├── src/
│   └── specsplitter/
│       ├── ingest/          # Document parsing (DOCX)
│       ├── normalize/        # Data models (Section, Reference)
│       ├── output/           # Markdown and constraints generation
│       ├── config/           # Settings and prompts
│       ├── utils/            # Utility functions
│       └── cli/              # Command-line interface
├── specs/                    # Test case formats and specifications
├── data/                     # Input documents (DOCX files)
└── tests/                    # Test suite
```

## Pipeline Flow

1. **Ingest**: Parse DOCX files into structured elements
2. **Parse**: Extract sections, tables, and references
3. **Normalize**: Convert to canonical data structures (Section, Reference)
4. **Output**: Generate Markdown context, validity constraints, or test cases

## Features

- **Section Extraction**: Automatically identifies and extracts hierarchical sections from 3GPP-style documents
- **Table Parsing**: Extracts tables with headers, rows, and embedded references
- **Reference Resolution**: Identifies and extracts clause and document references
- **Keyword Search**: Find relevant sections and paragraphs by keyword
- **Constraint Generation**: Use LLM to extract input-related validity constraints from specifications
- **Test Case Generation**: Generate extremal test cases (boundary conditions) from constraints
- **Adaptive Chunking**: Intelligent document splitting that respects hierarchical structure
- **Rate Limiting**: Built-in rate limiting and retry logic for API calls
- **Duplicate Removal**: Automatic removal of duplicate constraints and test cases

## Development

### Running Tests

```bash
# Run smoke test
python tests/test_smoke.py
```

### Adding New Features

The codebase is organized by pipeline stage:
- Add new parsers in `src/specsplitter/ingest/`
- Add new output formats in `src/specsplitter/output/`
- Add new data models in `src/specsplitter/normalize/`

## License

[Add your license here]

