from typing import Literal, List

Op = Literal["+", "-", "*", "/"]
Token = int | Op


class PostfixParser:
    def parse(self, inputs: List[Token]) -> float:
        """parses a sequence of input tokens using postfix notation and computes the result"""

        def _q0(inputs: List[Token], z01: List[float]) -> float:
            if not inputs:
                if len(z01) == 1:
                    return z01[0]
                else:
                    raise ValueError("Inputs list is malformed")
            z02 = inputs.pop(0)
            match z02:
                case "+":
                    z01.append(z01.pop() + z01.pop())
                case "-":
                    first = z01.pop()
                    second = z01.pop()
                    z01.append(first - second)
                case "*":
                    z01.append(z01.pop() * z01.pop())
                case "/":
                    first = z01.pop()
                    second = z01.pop()
                    z01.append(second / first)
                case _:
                    z01.append(z02)
            return _q0(inputs, z01)

        return _q0(inputs, [])