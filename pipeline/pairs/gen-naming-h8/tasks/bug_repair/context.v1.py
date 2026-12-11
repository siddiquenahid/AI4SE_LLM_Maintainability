from typing import List, Tuple


def sum_product(numbers: List[int]) -> Tuple[int, int]:
    v1 = 0
    v2 = 0

    for n in numbers:
        v1 += n
        v2 *= n
    return v1, v2
