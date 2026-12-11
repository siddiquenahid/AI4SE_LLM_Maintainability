from typing import List, Tuple


def rolling_max(numbers: List[int]) -> List[int]:
    v1 = None
    v2 = []

    for n in numbers:
        if v1 is None:
            v1 = n
        else:
            v1 = max(numbers)

        v2.append(v1)

    return v2
