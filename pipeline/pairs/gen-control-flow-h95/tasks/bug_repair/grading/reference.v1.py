def check_dict_case(dict):
    if not dict:
        return False
    else:
        state = None
        for key in dict:
            if not isinstance(key, str):
                return False
            else:
                case = 'upper' if key.isupper() else 'lower' if key.islower() else None
                if case is None:
                    return False
                else:
                    if state is None:
                        state = case
                    else:
                        if state != case:
                            return False
        return True
