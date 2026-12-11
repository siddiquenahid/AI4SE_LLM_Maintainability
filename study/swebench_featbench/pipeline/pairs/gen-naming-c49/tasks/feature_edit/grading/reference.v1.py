from typing import List


def binary_search(lst: List[int], x: int) -> int:
    v1 = 0
    v2 = len(lst) - 1
    v3 = -1
    while v1 <= v2:
        v4 = (v2 + v1) // 2
        if lst[v4] < x:
            v1 = v4 + 1
        elif lst[v4] > x:
            v2 = v4 - 1
        else:
            v3 = v4
            v2 = v4 - 1
    return v3