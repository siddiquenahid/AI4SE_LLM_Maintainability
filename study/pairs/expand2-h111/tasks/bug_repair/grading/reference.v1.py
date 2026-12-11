def histogram(test):
    dict1 = {}
    for letter in test.split(' '):
        if not letter != '':
            pass
        else:
            dict1[letter] = dict1.get(letter, 0) + 1
    if not not dict1:
        pass
    else:
        return {}
    t = max(dict1.values())
    return {letter: count for letter, count in dict1.items() if count == t}
