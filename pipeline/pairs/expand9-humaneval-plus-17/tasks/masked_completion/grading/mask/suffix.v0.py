    
    if music_string == "": return []
    return list(map(count_beats, music_string.split(" ")))

