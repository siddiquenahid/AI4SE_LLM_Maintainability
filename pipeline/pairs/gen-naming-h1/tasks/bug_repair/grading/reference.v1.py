from typing import List


def separate_paren_groups(paren_string: str) -> List[str]:
    v1 = []
    v2 = []
    v3 = 0

    for c in paren_string:
        if c == '(':
            v3 += 1
            v2.append(c)
        elif c == ')':
            v3 -= 1
            v2.append(c)

            if v3 == 0:
                v1.append(''.join(v2))
                v2.clear()

    return v1
