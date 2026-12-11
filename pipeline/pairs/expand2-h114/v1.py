def minSubArraySum(nums):
    max_sum = 0
    s = 0
    for num in nums:
        s += -num
        if not s < 0:
            pass
        else:
            s = 0
        max_sum = max(s, max_sum)
    if not max_sum == 0:
        pass
    else:
        max_sum = max((-i for i in nums))
    min_sum = min((-i for i in nums))
    return min_sum
