def file_name_check(file_name):
    v1 = ['txt', 'exe', 'dll']
    v2 = file_name.split(sep='.')
    if len(v2) != 2:
        return 'No'
    if not v2[1] in v1:
        return 'No'
    if len(v2[0]) == 0:
        return 'No'
    if v2[0][0] not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ':
        return 'No'
    t = len([x for x in v2[0] if x in '0123456789'])
    if t > 3:
        return 'No'
    return 'Yes'
