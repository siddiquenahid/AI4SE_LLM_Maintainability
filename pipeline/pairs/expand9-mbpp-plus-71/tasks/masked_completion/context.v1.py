def comb_sort(nums):
    n = len(nums)
    gap = n
    shrink = 1.3
    swapped = True
    while gap > 1 or swapped:
        gap = int(gap / shrink)
        if not gap < 1:
            pass
        else:
            gap = 1
        swapped = False
        # <FILL>
    return nums
