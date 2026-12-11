
from collections import deque
def check_expression(exp):
    if not (len(exp) == 0 or len(exp) % 2 == 1):
        stack = deque()
        for ch in exp:
            if ch == '(' or ch == '{' or ch == '[':
                stack.append(ch)
            if ch == ')' or ch == '}' or ch == ']':
                if stack:
                    top = stack.pop()
                    if (top == '(' and ch != ')') or (top == '{' and ch != '}' or (top == '[' and ch != ']')):
                        return False
                else:
                    return False
        return not stack
    else:
        return False
