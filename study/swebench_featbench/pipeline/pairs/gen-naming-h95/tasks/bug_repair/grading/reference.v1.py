def check_dict_case(dict):
    if not dict:
        return False
    v1 = None
    for v2 in dict:
        if not isinstance(v2, str):
            return False
        v3 = 'upper' if v2.isupper() else 'lower' if v2.islower() else None
        if v3 is None:
            return False
        if v1 is None:
            v1 = v3
        elif v1 != v3:
            return False
    return True
