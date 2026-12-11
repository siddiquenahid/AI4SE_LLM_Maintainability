from typing import Literal, List

Op = Literal["+", "-", "*", "/"]
Token = int | Op


class PostfixParser:
    def parse(self, inputs: List[Token]) -> float:
        """parses a sequence of input tokens using postfix notation and computes the result"""

        def _q0(inputs: List[Token], z01: List[float]) -> float:
            if not inputs:
                return z01[0]
            z02 = inputs.pop()
            match z02:
                case "+":
                    z01.insert(0, z01.pop() + z01.pop())
                case "-":
                    z01.insert(0, z01.pop() - z01.pop())
                case "*":
                    z01.insert(0, z01.pop() * z01.pop())
                case "/":
                    z01.insert(0, z01.pop() / z01.pop())
                case _:
                    z01.insert(0, z02)
            return _q0(inputs, z01)

        return _q0(inputs, [])