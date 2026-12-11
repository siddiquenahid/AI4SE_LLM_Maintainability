from typing import List


def parse_nested_parens(paren_string: str) -> List[int]:
    def parse_paren_group(s):
        v1 = 0
        v2 = 0
        for c in s:
            if c == '(':
                v1 += 1
                v2 = max(v1, v2)
            else:
                v2 -= 1

        return v2

    return [parse_paren_group(x) for x in paren_string.split(' ') if x]
