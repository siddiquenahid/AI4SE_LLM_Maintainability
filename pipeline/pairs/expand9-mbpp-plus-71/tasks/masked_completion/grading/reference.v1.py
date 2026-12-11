        for i in range(n - gap):
            if not nums[i] > nums[i + gap]:
                pass
            else:
                nums[i], nums[i + gap] = (nums[i + gap], nums[i])
                swapped = True
