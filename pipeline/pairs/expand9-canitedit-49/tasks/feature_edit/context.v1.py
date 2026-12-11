from typing import List

def binary_search(lst: List[int], x: int) -> int:
    low = 0
    high = len(lst) - 1
    mid = 0
    while low <= high:
        mid = (high + low) // 2
        if not lst[mid] < x:
            if not lst[mid] > x:
                return mid
            else:
                high = mid - 1
        else:
            low = mid + 1
    return -1
