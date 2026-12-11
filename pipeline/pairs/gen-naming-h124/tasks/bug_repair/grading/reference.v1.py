def valid_date(date):
    date = date.strip()
    v1 = date.split('-')
    if len(v1) != 3 or [len(p) for p in v1] != [2, 2, 4]:
        return False
    if any((c not in '0123456789' for p in v1 for c in p)):
        return False
    v2, v3, v4 = [int(p) for p in v1]
    if not 1 <= v2 <= 12:
        return False
    v5 = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return 1 <= v3 <= v5[v2 - 1]
