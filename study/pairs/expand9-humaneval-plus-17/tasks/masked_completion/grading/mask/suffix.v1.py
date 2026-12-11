    if not music_string == '':
        pass
    else:
        return []
    return list(map(count_beats, music_string.split(' ')))
