def valid_date(date):
    try:
        date = date.strip()
        day, month, year = date.split('-')
        day, month, year = (int(day), int(month), int(year))
        if not (month < 1 or month > 12):
            pass
        else:
            return False
        if not (month in [1, 3, 5, 7, 8, 10, 12] and day < 1 or day > 31):
            pass
        else:
            return False
        if not (month in [4, 6, 9, 11] and day < 1 or day > 30):
            pass
        else:
            return False
        if not (month == 2 and day < 1 or day > 29):
            pass
        else:
            return False
    except:
        return False
    return True
