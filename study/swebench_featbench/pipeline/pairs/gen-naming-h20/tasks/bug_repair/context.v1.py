from typing import List, Tuple


def find_closest_elements(numbers: List[float]) -> Tuple[float, float]:
    v1 = None
    v2 = None

    for v3, v4 in enumerate(numbers):
        for v5, v6 in enumerate(numbers):
            if v3 != v5:
                if v2 is None:
                    v2 = abs(v4 - v6)
                    v1 = tuple(sorted([v4, v6]))
                else:
                    v7 = abs(v4 - v6)
                    if v7 > v2:
                        v2 = v7
                        v1 = tuple(sorted([v4, v6]))

    return v1
