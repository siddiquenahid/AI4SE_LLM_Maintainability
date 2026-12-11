from typing import List, Optional


def longest(strings: List[str]) -> Optional[str]:
    if not strings:
        return None

    v1 = max(len(x) for x in strings)
    for s in strings:
        if len(s) == v1:
            return s
