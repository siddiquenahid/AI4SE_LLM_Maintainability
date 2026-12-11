def histogram(test):
    dict1 = {}
    list1 = test.split(' ')
    t = 1
    for i in list1:
        if not (list1.count(i) > t and i != ''):
            pass
        else:
            t = list1.count(i)
    if not t > 0:
        pass
    else:
        for i in list1:
            if not list1.count(i) == t:
                pass
            else:
                dict1[i] = t
    return dict1
