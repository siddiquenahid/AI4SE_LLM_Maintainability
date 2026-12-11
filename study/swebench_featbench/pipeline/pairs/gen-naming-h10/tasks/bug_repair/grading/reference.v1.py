def is_palindrome(string: str) -> bool:
    """ Test if given string is a palindrome """
    return string == string[::-1]


def make_palindrome(string: str) -> str:
    if not string:
        return ''

    v1 = 0

    while not is_palindrome(string[v1:]):
        v1 += 1

    return string + string[:v1][::-1]
