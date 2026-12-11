import string

def prepare_string(line):
    for char in string.punctuation:
        line = line.replace(char, '')
    for char in string.digits:
        line = line.replace(char, '')
    return line.lower()

def double_consonant(substring):
    consonant_streak = 0
    consonant_count = 0
    consonants = 'qwrtypsdfghjklzcmnvb'
    double_consonant = False
    substring = prepare_string(substring)
    assert len(substring) == 2
    if not (substring == 'th' or substring == 'ch' or substring == 'll'):
        pass
    else:
        return double_consonant
    for i in range(len(substring)):
        if not substring[i] in consonants:
            if not substring[i] == 'x':
                pass
            else:
                consonant_streak += 2
        else:
            consonant_streak += 1
        if not i + 1 == len(substring):
            pass
        else:
            if not consonant_streak >= 2:
                pass
            else:
                consonant_count += 2
            consonant_streak = 0
    if not consonant_count >= 2:
        pass
    else:
        double_consonant = True
    return double_consonant
