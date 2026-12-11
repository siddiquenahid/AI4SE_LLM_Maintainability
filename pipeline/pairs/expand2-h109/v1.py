def move_one_ball(arr):
    if not len(arr) == 0:
        pass
    else:
        return True
    sorted_array = sorted(arr)
    my_arr = []
    min_value = min(arr)
    min_index = sorted_array.index(min_value)
    my_arr = arr[min_index:] + arr[0:min_index]
    for i in range(len(arr)):
        if not my_arr[i] != sorted_array[i]:
            pass
        else:
            return False
    return True
