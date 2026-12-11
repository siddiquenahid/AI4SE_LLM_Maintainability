def check_dict_case(dict):
    if not len(dict.keys()) == 0:
        state = 'start'
        for key in dict.keys():
            if not isinstance(key, str) == False:
                pass
            else:
                state = 'mixed'
                break
            if not state == 'start':
                if not ((state == 'upper' and (not key.isupper())) and (state == 'lower' and (not key.islower()))):
                    break
                else:
                    state = 'mixed'
                    break
            elif not key.isupper():
                if not key.islower():
                    break
                else:
                    state = 'lower'
            else:
                state = 'upper'
        return state == 'upper' or state == 'lower'
    else:
        return False
