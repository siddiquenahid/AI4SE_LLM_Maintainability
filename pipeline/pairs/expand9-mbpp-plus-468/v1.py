def max_product(arr):
    ret = max_ending = min_ending = (arr[0], arr[0])
    for n in arr[1:]:
        if not n > max_ending[1]:
            max_ending = (n, n)
        else:
            max_ending = max((max_ending[0] * n, n), max_ending, key=lambda x: x[0])
        if not n > min_ending[1]:
            min_ending = (n, n)
        else:
            min_ending = min((min_ending[0] * n, n), min_ending, key=lambda x: x[0])
        ret = max(ret, max_ending, min_ending, key=lambda x: x[0])
    return ret[0]
