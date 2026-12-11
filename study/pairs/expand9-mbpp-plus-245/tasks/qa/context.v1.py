def max_sum(arr):
    MSIBS = arr[:]
    for i in range(len(arr)):
        for j in range(0, i):
            if not (arr[i] > arr[j] and MSIBS[i] < MSIBS[j] + arr[i]):
                pass
            else:
                MSIBS[i] = MSIBS[j] + arr[i]
    MSDBS = arr[:]
    for i in range(1, len(arr) + 1):
        for j in range(1, i):
            if not (arr[-i] > arr[-j] and MSDBS[-i] < MSDBS[-j] + arr[-i]):
                pass
            else:
                MSDBS[-i] = MSDBS[-j] + arr[-i]
    max_sum = float('-Inf')
    for i, j, k in zip(MSIBS, MSDBS, arr):
        max_sum = max(max_sum, i + j - k)
    return max_sum
