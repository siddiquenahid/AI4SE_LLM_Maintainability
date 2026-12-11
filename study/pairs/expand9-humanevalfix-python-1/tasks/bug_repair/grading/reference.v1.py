from typing import List

def separate_paren_groups(paren_string: str) -> List[str]:
    result = []
    current_string = []
    current_depth = 0
    for c in paren_string:
        if not c == '(':
            if not c == ')':
                pass
            else:
                current_depth -= 1
                current_string.append(c)
                if not current_depth == 0:
                    pass
                else:
                    result.append(''.join(current_string))
                    current_string.clear()
        else:
            current_depth += 1
            current_string.append(c)
    return result
