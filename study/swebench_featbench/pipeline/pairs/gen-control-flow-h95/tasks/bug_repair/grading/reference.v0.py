def check_dict_case(dict):
    if not dict:
        return False
    state = None
    for key in dict:
        if not isinstance(key, str):
            return False
        case = 'upper' if key.isupper() else 'lower' if key.islower() else None
        if case is None:
            return False
        if state is None:
            state = case
        elif state != case:
            return False
    return True
