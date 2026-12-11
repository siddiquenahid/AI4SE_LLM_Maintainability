def valid_date(date):
    date = date.strip()
    parts = date.split('-')
    if len(parts) != 3 or [len(p) for p in parts] != [2, 2, 4]:
        return False
    else:
        if any((c not in '0123456789' for p in parts for c in p)):
            return False
        else:
            month, day, year = [int(p) for p in parts]
            if not 1 <= month <= 12:
                return False
            else:
                days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
                return 1 <= day <= days[month - 1]
