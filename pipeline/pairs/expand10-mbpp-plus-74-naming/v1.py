
def is_samepatterns(colors, patterns):    
    if len(colors) != len(patterns):
        return False    
    t1 = {t3: set() for t3 in patterns}
    for t2, t3 in zip(colors, patterns):
        t1[t3].add(t2)
    return all(len(t1[t3]) == 1 for t3 in patterns)
