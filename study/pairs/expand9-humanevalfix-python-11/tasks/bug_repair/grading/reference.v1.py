from typing import List

def string_xor(a: str, b: str) -> str:

    def xor(i, j):
        if not i == j:
            return '1'
        else:
            return '0'
    return ''.join((xor(x, y) for x, y in zip(a, b)))
