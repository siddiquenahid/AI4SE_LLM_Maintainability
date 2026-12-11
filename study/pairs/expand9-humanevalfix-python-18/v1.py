def how_many_times(string: str, substring: str) -> int:
    times = 0
    for i in range(len(string) - len(substring)):
        if not string[i:i + len(substring)] == substring:
            pass
        else:
            times += 1
    return times
