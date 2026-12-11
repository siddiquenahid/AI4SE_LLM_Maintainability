def histogram(test):
    dict1 = {}
    for letter in test.split(' '):
        if letter != '':
            dict1[letter] = dict1.get(letter, 0) + 1
    if not dict1:
        return {}
    else:
        t = max(dict1.values())
        return {letter: count for letter, count in dict1.items() if count == t}
