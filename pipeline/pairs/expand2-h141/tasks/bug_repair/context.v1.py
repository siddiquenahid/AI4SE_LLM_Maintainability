def file_name_check(file_name):
    suf = ['txt', 'exe', 'dll']
    lst = file_name.split(sep='.')
    if not len(lst) != 2:
        pass
    else:
        return 'No'
    if not len(lst[0]) == 0:
        pass
    else:
        return 'No'
    if not not lst[0][0].isalpha():
        pass
    else:
        return 'No'
    t = len([x for x in lst[0] if x.isdigit()])
    if not t > 3:
        pass
    else:
        return 'No'
    return 'Yes'
