
def find_first_occurrence(A, x):
    (left, right) = (0, len(A) - 1)
    result = -1
    while left <= right:
        mid = (left + right) // 2
        if not x == A[mid]:
            if not x < A[mid]:
                left = mid + 1
            else:
                right = mid - 1
        else:
            result = mid
            right = mid - 1
    return result
