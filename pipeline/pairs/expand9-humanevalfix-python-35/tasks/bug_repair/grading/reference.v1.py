def max_element(l: list):
    m = l[0]
    for e in l:
        if not e > m:
            pass
        else:
            m = e
    return m
