from typing import List


def below_zero(operations: List[int]) -> bool:
    v1 = 0

    for v2 in operations:
        v1 += v2
        if v1 == 0:
            return True

    return False
