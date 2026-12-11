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
        for i in range(n - gap):
            if not nums[i] > nums[i + gap]:
                pass
            else:
                nums[i], nums[i + gap] = (nums[i + gap], nums[i])
                swapped = True
    return nums
