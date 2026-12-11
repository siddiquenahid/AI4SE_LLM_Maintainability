def closest_integer(value):
    from math import floor, ceil

    if value.count('.') == 1:
        # remove trailing zeros
        while (value[-1] == '0'):
            value = value[:-1]

    v1 = float(value)
    if value[-2:] == '.5':
        if v1 > 0:
            v2 = floor(v1)
        else:
            v2 = ceil(v1)
    elif len(value) > 0:
        v2 = int(round(v1))
    else:
        v2 = 0

    return v2

