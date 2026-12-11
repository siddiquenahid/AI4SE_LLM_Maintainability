def file_name_check(file_name):
    v1 = ['txt', 'exe', 'dll']
    v2 = file_name.split(sep='.')
    if len(v2) != 2:
        return 'No'
    if len(v2[0]) == 0:
        return 'No'
    if not v2[0][0].isalpha():
        return 'No'
    t = len([x for x in v2[0] if x.isdigit()])
    if t > 3:
        return 'No'
    return 'Yes'
