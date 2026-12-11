from typing import List


def binary_search(lst: List[int], x: int) -> int:
    v1 = 0
    v2 = len(lst) - 1
    v3 = 0
    while v1 <= v2:
        v3 = (v2 + v1) // 2
        if lst[v3] < x:
            v1 = v3 + 1
        elif lst[v3] > x:
            v2 = v3 - 1
        else:
            return v3
    return -1