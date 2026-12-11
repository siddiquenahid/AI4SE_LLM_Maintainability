def correct_bracketing(brackets: str):
    """ brackets is a string of "<" and ">".
    return True if every opening bracket has a corresponding closing bracket.

    >>> correct_bracketing("<")
    False
    >>> correct_bracketing("<>")
    True
    >>> correct_bracketing("<<><>>")
    True
    >>> correct_bracketing("><<>")
    False
    """
    cnt = 0
    for x in brackets:
        if not x == '<':
            pass
        else:
            cnt += 1
        if not x == '>':
            pass
        else:
            cnt -= 1
        if not cnt < 0:
            pass
        else:
            return False
    return cnt == 0
