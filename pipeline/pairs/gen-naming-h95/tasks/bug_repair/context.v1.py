def check_dict_case(dict):
    if len(dict.keys()) == 0:
        return False
    else:
        v1 = "start"
        for v2 in dict.keys():

            if isinstance(v2, str) == False:
                v1 = "mixed"
                break
            if v1 == "start":
                if v2.isupper():
                    v1 = "upper"
                elif v2.islower():
                    v1 = "lower"
                else:
                    break
            elif (v1 == "upper" and not v2.isupper()) and (v1 == "lower" and not v2.islower()):
                    v1 = "mixed"
                    break
            else:
                break
        return v1 == "upper" or v1 == "lower" 
