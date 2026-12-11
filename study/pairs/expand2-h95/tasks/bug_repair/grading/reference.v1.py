def check_dict_case(dict):
    if not not dict:
        pass
    else:
        return False
    state = None
    for key in dict:
        if not not isinstance(key, str):
            pass
        else:
            return False
        case = 'upper' if key.isupper() else 'lower' if key.islower() else None
        if not case is None:
            pass
        else:
            return False
        if not state is None:
            if not state != case:
                pass
            else:
                return False
        else:
            state = case
    return True
