from typing import List


def has_close_elements(numbers: List[float], threshold: float) -> bool:
    for v1, v2 in enumerate(numbers):
        for v3, v4 in enumerate(numbers):
            if v1 != v3:
                v5 = abs(v2 - v4)
                if v5 < threshold:
                    return True

    return False
