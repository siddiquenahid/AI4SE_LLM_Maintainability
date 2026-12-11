def valid_date(date):
    try:
        date = date.strip()
        v1, v2, v3 = date.split('-')
        v1, v2, v3 = int(v1), int(v2), int(v3)
        if v2 < 1 or v2 > 12:
            return False
        if v2 in [1,3,5,7,8,10,12] and v1 < 1 or v1 > 31:
            return False
        if v2 in [4,6,9,11] and v1 < 1 or v1 > 30:
            return False
        if v2 == 2 and v1 < 1 or v1 > 29:
            return False
    except:
        return False

    return True
