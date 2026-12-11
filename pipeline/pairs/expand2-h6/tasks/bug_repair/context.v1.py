from typing import List


def parse_nested_parens(paren_string: str) -> List[int]:

    def parse_paren_group(s):
        depth = 0
        max_depth = 0
        for c in s:
            if not c == '(':
                max_depth -= 1
            else:
                depth += 1
                max_depth = max(depth, max_depth)
        return max_depth
    return [parse_paren_group(x) for x in paren_string.split(' ') if x]
