# generate_test_cases.py
"""
Module for generating extremal test cases from constraints using LLM.
"""

import json
import os
import time
from pathlib import Path
from typing import Dict, List, Tuple

from specsplitter.config.prompts import TESTCASE_GENERATION_PROMPT

# Try to load .env file if python-dotenv is available
try:
    from dotenv import load_dotenv
    # Load .env from project root
    project_root = Path(__file__).parent.parent.parent.parent
    env_path = project_root / ".env"
    if env_path.exists():
        try:
            load_dotenv(env_path)
        except (PermissionError, OSError):
            # .env file exists but can't be read (permissions issue)
            # Will fall back to environment variables
            pass
except ImportError:
    # python-dotenv not installed, will use environment variables directly
    pass


def generate_test_cases(
    constraints_path: str,
    test_case_format_path: str,
    output_path: str,
    api_key: str = None,
    model: str = "gpt-5-mini",
    constraints_per_batch: int = 20,
    delay_between_requests: float = 1.2,
) -> List[Dict]:
    """
    Generate extremal test cases from constraints.
    
    Args:
        constraints_path: Path to JSON file containing constraints
        test_case_format_path: Path to test case format JSON file
        output_path: Path to save generated test cases JSON file
        api_key: OpenAI API key (if None, will try to load from OPENAI_API_KEY env var)
        model: OpenAI model to use (default: gpt-5-mini)
        constraints_per_batch: Number of constraints to process per batch (default: 20)
        delay_between_requests: Delay in seconds between API requests (default: 1.2)
    
    Returns:
        List of test case dictionaries
    """
    # Get API key from parameter, environment variable, or .env file
    if api_key is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError(
                "API key not provided. Set OPENAI_API_KEY environment variable, "
                "add it to .env file, or pass it as api_key parameter."
            )
    
    # Load constraints
    constraints = _load_constraints(constraints_path)
    print(f"Loaded {len(constraints)} constraints from {constraints_path}")
    
    # Remove duplicate constraints
    constraints = _remove_duplicate_constraints(constraints)
    print(f"After removing duplicates: {len(constraints)} unique constraints")
    
    # Load test case format
    test_case_format = _load_test_case_format(test_case_format_path)
    
    # Batch constraints
    batches = _batch_constraints(constraints, constraints_per_batch)
    print(f"Split into {len(batches)} batches ({constraints_per_batch} constraints per batch)\n")
    
    # Process each batch
    all_test_cases: List[Dict] = []
    for batch_number, batch in enumerate(batches, 1):
        print(f"Processing batch {batch_number}/{len(batches)} ({len(batch)} constraints)...", end=" ", flush=True)
        
        try:
            test_cases = _call_llm_for_test_cases(
                batch, test_case_format, TESTCASE_GENERATION_PROMPT, api_key, model
            )
            
            # Ensure unique test IDs
            test_cases = _ensure_unique_test_ids(test_cases, batch_number)
            all_test_cases.extend(test_cases)
            
            print(f"✓ Generated {len(test_cases)} test cases")
        except Exception as e:
            print(f"✗ Error: {e}")
            # Continue with next batch instead of failing completely
            continue
        
        # Rate limiting: delay between requests (except for last batch)
        if batch_number < len(batches):
            time.sleep(delay_between_requests)
    
    # Remove duplicate test cases
    all_test_cases = _remove_duplicate_test_cases(all_test_cases)
    print(f"\n✓ Completed! Generated {len(all_test_cases)} unique test cases from {len(constraints)} constraints")
    
    # Save to file
    _save_test_cases(all_test_cases, output_path)
    print(f"✓ Test cases saved to {output_path}")
    
    return all_test_cases


def _load_constraints(constraints_path: str) -> List[Tuple[List[str], str]]:
    """Load constraints from JSON file and convert to internal format."""
    path = Path(constraints_path)
    if not path.exists():
        raise FileNotFoundError(f"Constraints file not found: {constraints_path}")
    
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    
    if not isinstance(data, list):
        raise ValueError(f"Constraints file must contain a JSON array, got {type(data)}")
    
    constraints: List[Tuple[List[str], str]] = []
    for item in data:
        if isinstance(item, dict):
            keywords = item.get("keywords", [])
            sentence = item.get("sentence", "")
            if sentence:
                constraints.append((keywords, sentence))
    
    return constraints


def _remove_duplicate_constraints(constraints: List[Tuple[List[str], str]]) -> List[Tuple[List[str], str]]:
    """Remove duplicate constraints based on sentence text."""
    seen_sentences: set[str] = set()
    unique_constraints: List[Tuple[List[str], str]] = []
    
    for keywords, sentence in constraints:
        sentence_normalized = sentence.strip().lower()
        if sentence_normalized not in seen_sentences:
            seen_sentences.add(sentence_normalized)
            unique_constraints.append((keywords, sentence))
    
    return unique_constraints


def _batch_constraints(
    constraints: List[Tuple[List[str], str]],
    constraints_per_batch: int,
) -> List[List[Tuple[List[str], str]]]:
    """Split constraints into batches of specified size."""
    batches: List[List[Tuple[List[str], str]]] = []
    
    for i in range(0, len(constraints), constraints_per_batch):
        batch = constraints[i : i + constraints_per_batch]
        batches.append(batch)
    
    return batches


def _format_constraints_for_prompt(constraints_batch: List[Tuple[List[str], str]]) -> str:
    """Format constraints batch into a readable string for the prompt."""
    lines: List[str] = []
    
    for i, (keywords, sentence) in enumerate(constraints_batch, 1):
        keywords_str = ", ".join(keywords) if keywords else "N/A"
        lines.append(f"{i}. Keywords: [{keywords_str}]")
        lines.append(f"   Constraint: {sentence}")
        lines.append("")
    
    return "\n".join(lines)


def _call_llm_for_test_cases(
    constraints_batch: List[Tuple[List[str], str]],
    test_case_format: str,
    system_prompt: str,
    api_key: str,
    model: str,
    max_retries: int = 3,
    base_delay: float = 1.0,
) -> List[Dict]:
    """
    Call OpenAI API to generate test cases from constraints batch.
    
    Implements exponential backoff for rate limiting and transient errors.
    """
    try:
        from openai import OpenAI, RateLimitError, APIError
    except ImportError:
        raise ImportError("openai library is required. Install it with: pip install openai")
    
    client = OpenAI(api_key=api_key)
    
    # Format constraints for prompt
    constraints_text = _format_constraints_for_prompt(constraints_batch)
    
    user_prompt = f"""Test case format (JSON):
{test_case_format}

Constraints:
{constraints_text}

Generate extremal test cases for the above constraints."""
    
    # Retry logic with exponential backoff
    for attempt in range(max_retries):
        try:
            create_params = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            
            response = client.chat.completions.create(**create_params)
            
            response_text = response.choices[0].message.content.strip()
            return _parse_test_case_response(response_text)
            
        except RateLimitError as e:
            if attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)
                if hasattr(e, "retry_after") and e.retry_after:
                    delay = float(e.retry_after)
                print(f"Rate limit hit, waiting {delay:.1f}s before retry {attempt + 2}/{max_retries}...", end=" ", flush=True)
                time.sleep(delay)
            else:
                raise Exception(f"Rate limit exceeded after {max_retries} attempts: {e}")
                
        except APIError as e:
            if attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)
                print(f"API error, waiting {delay:.1f}s before retry {attempt + 2}/{max_retries}...", end=" ", flush=True)
                time.sleep(delay)
            else:
                raise Exception(f"API error after {max_retries} attempts: {e}")
        
        except Exception as e:
            raise
    
    raise Exception("Failed to get response after all retries")


def _parse_test_case_response(response_text: str) -> List[Dict]:
    """Parse the LLM JSON response into a list of test case dictionaries."""
    try:
        # Try to extract JSON from response (in case there's markdown or other text)
        response_text = response_text.strip()
        
        # Remove markdown code blocks if present
        if response_text.startswith("```"):
            lines = response_text.split("\n")
            # Remove first line (```json or ```)
            lines = lines[1:]
            # Remove last line (```)
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            response_text = "\n".join(lines)
        
        test_cases_data = json.loads(response_text)
        
        if not isinstance(test_cases_data, list):
            return []
        
        # Validate each test case is a dictionary
        result: List[Dict] = []
        for test_case in test_cases_data:
            if isinstance(test_case, dict):
                result.append(test_case)
        
        return result
    except (json.JSONDecodeError, ValueError, TypeError, IndexError) as e:
        print(f"Warning: Failed to parse response: {e}")
        return []


def _ensure_unique_test_ids(test_cases: List[Dict], batch_number: int) -> List[Dict]:
    """Ensure test_id uniqueness across batches by prefixing with batch number."""
    result: List[Dict] = []
    
    for test_case in test_cases:
        test_case_copy = test_case.copy()
        
        # Prefix test_id with batch number if it exists
        if "test_id" in test_case_copy:
            original_id = str(test_case_copy["test_id"])
            test_case_copy["test_id"] = f"batch{batch_number}_{original_id}"
        else:
            # Generate a test_id if missing
            test_case_copy["test_id"] = f"batch{batch_number}_test_{len(result) + 1}"
        
        result.append(test_case_copy)
    
    return result


def _remove_duplicate_test_cases(test_cases: List[Dict]) -> List[Dict]:
    """Remove duplicate test cases based on their content."""
    seen_test_cases: set[str] = set()
    unique_test_cases: List[Dict] = []
    
    for test_case in test_cases:
        # Create a normalized representation for comparison
        # Sort keys and convert to JSON string for comparison
        normalized = json.dumps(test_case, sort_keys=True)
        
        if normalized not in seen_test_cases:
            seen_test_cases.add(normalized)
            unique_test_cases.append(test_case)
    
    return unique_test_cases


def _load_test_case_format(file_path: str) -> str:
    """Load and return the test case format JSON as a string."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Test case format file not found: {file_path}")
    
    with open(path, "r", encoding="utf-8") as file:
        return file.read()


def _save_test_cases(test_cases: List[Dict], output_path: str) -> None:
    """Save test cases to a JSON file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, "w", encoding="utf-8") as file:
        json.dump(test_cases, file, indent=2, ensure_ascii=False)

