def histogram(test):
    v1 = {}
    for v2 in test.split(' '):
        if v2 != '':
            v1[v2] = v1.get(v2, 0) + 1
    if not v1:
        return {}
    t = max(v1.values())
    return {v3: v4 for v3, v4 in v1.items() if v4 == t}
