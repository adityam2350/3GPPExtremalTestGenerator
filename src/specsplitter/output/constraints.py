# generate_validity_constraints.py
"""
Module for generating validity constraints from specification documents using LLM.
"""

import json
import os
import time
from pathlib import Path
from typing import Dict, List, Tuple

from specsplitter.ingest.docx_parser import parse_docx
from specsplitter.config.settings import DEFAULTS
from specsplitter.config.prompts import CONSTRAINT_PROMPT
from specsplitter.normalize.models import Section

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


def generate_constraints(
    docx_path: str,
    api_key: str = None,
    model: str = "gpt-4",
    test_case_format_path: str = "specs/test_input_format.json",
    max_chunk_size: int = 50000,
    requests_per_minute: int = 50,
    delay_between_requests: float = 1.2,
) -> List[Tuple[List[str], str]]:
    """
    Generate validity constraints from a DOCX specification file.
    
    Uses adaptive chunking strategy:
    - Starts with level 2 sections (X.Y format)
    - For sections exceeding max_chunk_size, processes subsections individually
    - Maintains document structure while keeping chunks manageable
    
    Args:
        docx_path: Path to the DOCX file
        api_key: OpenAI API key (if None, will try to load from OPENAI_API_KEY env var)
        model: OpenAI model to use (default: gpt-4)
        test_case_format_path: Path to test case format JSON file
        max_chunk_size: Maximum chunk size in characters (default: 50000)
        requests_per_minute: Rate limit for API requests (default: 50)
        delay_between_requests: Delay in seconds between requests (default: 1.2)
    
    Returns:
        List of (keywords, constraint_sentence) tuples
    """
    # Get API key from parameter, environment variable, or .env file
    if api_key is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError(
                "API key not provided. Set OPENAI_API_KEY environment variable, "
                "add it to .env file, or pass it as api_key parameter."
            )
    
    parsing_config = DEFAULTS.ingest
    root_sections = parse_docx(docx_path, parsing_config)
    
    level_2_sections = _find_level_2_sections(root_sections)
    test_case_format = _load_test_case_format(test_case_format_path)
    
    # Get optimal chunks using adaptive strategy
    chunks = _find_optimal_chunks(level_2_sections, max_chunk_size)
    
    print(f"Processing {len(chunks)} chunks with rate limiting...")
    print(f"Rate limit: {requests_per_minute} requests/minute")
    print(f"Delay between requests: {delay_between_requests} seconds\n")
    
    all_constraints: List[Tuple[List[str], str]] = []
    for i, (section, section_text) in enumerate(chunks, 1):
        print(f"Processing chunk {i}/{len(chunks)}: §{section.number} ({len(section_text):,} chars)...", end=" ", flush=True)
        
        try:
            constraints = _call_llm_for_section(
                section_text, test_case_format, CONSTRAINT_PROMPT, api_key, model
            )
            all_constraints.extend(constraints)
            print(f"✓ Found {len(constraints)} constraints")
        except Exception as e:
            print(f"✗ Error: {e}")
            # Continue with next chunk instead of failing completely
            continue
        
        # Rate limiting: delay between requests (except for last chunk)
        if i < len(chunks):
            time.sleep(delay_between_requests)
    
    print(f"\n✓ Completed! Generated {len(all_constraints)} total constraints from {len(chunks)} chunks")
    return all_constraints


def _find_level_2_sections(root_sections: Dict[str, Section]) -> List[Section]:
    """Find all level 2 sections (X.Y format) or use parent sections if no level 2 children exist."""
    result_sections: List[Section] = []
    
    def is_level_2(section_number: str) -> bool:
        """Check if a section number is level 2 (X.Y format)."""
        parts = section_number.split(".")
        return len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit()
    
    def find_level_2_in_subtree(section: Section) -> List[Section]:
        """Find all level 2 sections in the subtree of a given section."""
        level_2_sections: List[Section] = []
        if is_level_2(section.number):
            level_2_sections.append(section)
        for subsection in section.subsections.values():
            level_2_sections.extend(find_level_2_in_subtree(subsection))
        return level_2_sections
    
    def collect_sections(section_dict: Dict[str, Section]) -> None:
        """Recursively collect level 2 sections or parent sections if needed."""
        for section in section_dict.values():
            level_2_children = find_level_2_in_subtree(section)
            if level_2_children:
                result_sections.extend(level_2_children)
            else:
                result_sections.append(section)
    
    collect_sections(root_sections)
    return result_sections


def _extract_section_text(section: Section) -> str:
    """Extract all text content from a section including its subsections."""
    text_parts: List[str] = []
    
    text_parts.append(f"§{section.number} {section.title}")
    text_parts.append("")
    
    for paragraph in section.text:
        text_parts.append(paragraph)
        text_parts.append("")
    
    def extract_subsection_text(subsection: Section) -> None:
        """Recursively extract text from subsections."""
        text_parts.append(f"§{subsection.number} {subsection.title}")
        text_parts.append("")
        for paragraph in subsection.text:
            text_parts.append(paragraph)
            text_parts.append("")
        for subsubsection in subsection.subsections.values():
            extract_subsection_text(subsubsection)
    
    for subsection in section.subsections.values():
        extract_subsection_text(subsection)
    
    return "\n".join(text_parts).strip()


def _extract_section_text_only(section: Section) -> str:
    """Extract text from a section only, without including subsections."""
    text_parts: List[str] = [f"§{section.number} {section.title}", ""]
    for paragraph in section.text:
        text_parts.append(paragraph)
        text_parts.append("")
    return "\n".join(text_parts).strip()


def _find_optimal_chunks(
    sections: List[Section],
    max_chunk_size: int = 50000,
) -> List[Tuple[Section, str]]:
    """
    Find optimal chunks for constraint generation using adaptive strategy.
    
    Strategy:
    1. Start with level 2 sections (X.Y format)
    2. For each section, check if it (with all subsections) exceeds max_chunk_size
    3. If it does:
       - Extract the section's own text (without subsections)
       - Recursively process each immediate subsection individually
    4. If it doesn't exceed the limit:
       - Process the section with all its subsections as one chunk
    5. If a section itself (without subsections) exceeds the limit:
       - Split by paragraphs or process subsections if available
    
    This approach:
    - Respects document structure (processes at natural boundaries)
    - Keeps chunks manageable for LLM processing
    - Avoids unnecessary splitting of small sections
    - Handles large sections by going deeper into the hierarchy
    - Continues splitting recursively until chunks are manageable
    
    Returns:
        List of (section, text) tuples where section is the root section
        for this chunk and text is the full content to process.
    """
    chunks: List[Tuple[Section, str]] = []
    
    def process_section(section: Section) -> None:
        """Process a section, splitting if too large."""
        # Get text for this section only (no subsections)
        section_only_text = _extract_section_text_only(section)
        section_only_size = len(section_only_text)
        
        # If section has no subsections
        if not section.subsections:
            # If section itself is too large, we need to split it
            if section_only_size > max_chunk_size:
                # Try to split by paragraphs (rough approximation)
                # This is a fallback for very large leaf sections
                paragraphs = section.text
                current_chunk_parts = [f"§{section.number} {section.title}", ""]
                current_chunk_size = len(current_chunk_parts[0]) + len(current_chunk_parts[1])
                
                for para in paragraphs:
                    para_size = len(para) + 2  # +2 for newlines
                    if current_chunk_size + para_size > max_chunk_size and current_chunk_parts:
                        # Save current chunk
                        chunk_text = "\n".join(current_chunk_parts).strip()
                        if chunk_text:
                            chunks.append((section, chunk_text))
                        # Start new chunk
                        current_chunk_parts = [f"§{section.number} {section.title} (continued)", ""]
                        current_chunk_size = len(current_chunk_parts[0]) + len(current_chunk_parts[1])
                    
                    current_chunk_parts.append(para)
                    current_chunk_parts.append("")
                    current_chunk_size += para_size
                
                # Add final chunk
                if current_chunk_parts:
                    chunk_text = "\n".join(current_chunk_parts).strip()
                    if chunk_text:
                        chunks.append((section, chunk_text))
            else:
                # Section is small enough, add it
                if section_only_text.strip():
                    chunks.append((section, section_only_text))
            return
        
        # Section has subsections - calculate total size
        total_size = section_only_size
        for subsection in section.subsections.values():
            # Estimate size by getting full text (this is recursive)
            subsection_text = _extract_section_text(subsection)
            total_size += len(subsection_text)
        
        # If total would exceed limit, split into subsections
        if total_size > max_chunk_size:
            # Add current section's own text if it has content
            if section_only_text.strip():
                chunks.append((section, section_only_text))
            
            # Process each subsection individually (recursive)
            for subsection in sorted(section.subsections.values(), key=lambda s: s.number):
                process_section(subsection)
        else:
            # Total size is manageable, include section with all subsections
            full_text = _extract_section_text(section)
            # Double-check the full text isn't too large (safety check)
            if len(full_text) > max_chunk_size:
                # Still too large, split subsections
                if section_only_text.strip():
                    chunks.append((section, section_only_text))
                for subsection in sorted(section.subsections.values(), key=lambda s: s.number):
                    process_section(subsection)
            else:
                chunks.append((section, full_text))
    
    # Process each level 2 section
    for section in sections:
        process_section(section)
    
    return chunks


def _call_llm_for_section(
    section_text: str,
    test_case_format: str,
    constraint_prompt: str,
    api_key: str,
    model: str,
    max_retries: int = 3,
    base_delay: float = 1.0,
) -> List[Tuple[List[str], str]]:
    """
    Call OpenAI API to extract constraints from section text with retry logic.
    
    Implements exponential backoff for rate limiting and transient errors.
    """
    try:
        from openai import OpenAI, RateLimitError, APIError
    except ImportError:
        raise ImportError("openai library is required. Install it with: pip install openai")
    
    client = OpenAI(api_key=api_key)
    
    user_prompt = f"""Test case format (JSON):
{test_case_format}

RFC text chunk:
{section_text}"""
    
    # Retry logic with exponential backoff
    for attempt in range(max_retries):
        try:
            create_params = {
                "model": model,
                "messages": [
                    {"role": "system", "content": constraint_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }

            response = client.chat.completions.create(**create_params)
            
            response_text = response.choices[0].message.content.strip()
            return _parse_llm_response(response_text)
            
        except RateLimitError as e:
            if attempt < max_retries - 1:
                # Exponential backoff: wait longer on each retry
                delay = base_delay * (2 ** attempt)
                # If rate limit error includes retry_after, use that
                if hasattr(e, 'retry_after') and e.retry_after:
                    delay = float(e.retry_after)
                print(f"Rate limit hit, waiting {delay:.1f}s before retry {attempt + 2}/{max_retries}...", end=" ", flush=True)
                time.sleep(delay)
            else:
                raise Exception(f"Rate limit exceeded after {max_retries} attempts: {e}")
                
        except APIError as e:
            # Handle other API errors (server errors, etc.)
            if attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)
                print(f"API error, waiting {delay:.1f}s before retry {attempt + 2}/{max_retries}...", end=" ", flush=True)
                time.sleep(delay)
            else:
                raise Exception(f"API error after {max_retries} attempts: {e}")
        
        except Exception as e:
            # For other errors, don't retry
            raise
    
    # Should never reach here, but just in case
    raise Exception("Failed to get response after all retries")


def _parse_llm_response(response_text: str) -> List[Tuple[List[str], str]]:
    """Parse the LLM JSON response into a list of constraint tuples."""
    try:
        constraints_data = json.loads(response_text)
        if not isinstance(constraints_data, list):
            return []
        
        result: List[Tuple[List[str], str]] = []
        for item in constraints_data:
            if isinstance(item, list) and len(item) == 2:
                keywords = item[0]
                sentence = item[1]
                
                if isinstance(keywords, list) and isinstance(sentence, str):
                    keywords_list = [str(kw) for kw in keywords[:3]]
                    result.append((keywords_list, sentence))
        
        return result
    except (json.JSONDecodeError, ValueError, TypeError, IndexError):
        return []


def _load_test_case_format(file_path: str) -> str:
    """Load and return the test case format JSON as a string."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Test case format file not found: {file_path}")
    
    with open(file_path, "r", encoding="utf-8") as file:
        return file.read()

