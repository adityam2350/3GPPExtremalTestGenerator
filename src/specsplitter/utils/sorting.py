# sorting.py
"""
Utility functions for sorting section numbers.
"""

from typing import List


def numeric_sort_key(section_num: str) -> List[int]:
    """Convert a section number string to a list of integers for proper numeric sorting."""
    parts = []
    for part in section_num.split("."):
        try:
            parts.append(int(part))
        except ValueError:
            # Handle non-numeric parts (e.g., "A" in appendix)
            parts.append(0)
    return parts

