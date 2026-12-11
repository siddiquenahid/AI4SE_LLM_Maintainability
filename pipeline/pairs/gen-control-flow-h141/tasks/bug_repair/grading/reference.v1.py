def file_name_check(file_name):
    suf = ['txt', 'exe', 'dll']
    lst = file_name.split(sep='.')
    if len(lst) != 2:
        return 'No'
    else:
        if not lst[1] in suf:
            return 'No'
        else:
            if len(lst[0]) == 0:
                return 'No'
            else:
                if lst[0][0] not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ':
                    return 'No'
                else:
                    t = len([x for x in lst[0] if x in '0123456789'])
                    if t > 3:
                        return 'No'
                    else:
                        return 'Yes'
