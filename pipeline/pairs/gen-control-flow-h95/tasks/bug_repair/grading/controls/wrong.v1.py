def check_dict_case(dict):
    if len(dict.keys()) == 0:
        return False
    else:
        state = "start"
        for key in dict.keys():

            if isinstance(key, str) == False:
                state = "mixed"
                break
            else:
                if state == "start":
                    if key.isupper():
                        state = "upper"
                    else:
                        if key.islower():
                            state = "lower"
                        else:
                            break
                else:
                    if (state == "upper" and not key.isupper()) and (state == "lower" and not key.islower()):
                            state = "mixed"
                            break
                    else:
                        break
        return state == "upper" or state == "lower" 
