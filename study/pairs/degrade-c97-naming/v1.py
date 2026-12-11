from typing import List, Tuple


class Cell:
    def __init__(self, pay1, pay2):
        self.pay1 = pay1
        self.pay2 = pay2


class Game:
    def __init__(self, p1: List[str], p2: List[str], payoffs: List[List[Cell]]) -> None:
        """
        p1: list of strategies for player 1
        p2: list of strategies for player 2
        payoffs: list of lists of Cells, representing the payoff matrix

        Example game:
              A     B
          |-----|-----|
        X | 1,2 | 2,1 |
          |-----|-----|
        Y | 3,3 | 4,4 |
          |-----|-----|

        p1 = ["X", "Y"]
        p2 = ["A", "B"]
        payoffs = [
            [Cell(1, 2), Cell(2, 1)],
            [Cell(3, 3), Cell(4, 4)]
        ]
        """

        # validate that this is a proper payoff matrix
        assert len(p1) == len(payoffs)
        assert len(p2) == len(payoffs[0])
        assert all(len(z01) == len(p2) for z01 in payoffs)

        self.p1 = p1
        self.p2 = p2
        self.payoffs = payoffs

    def does_dominate(self, s1: str, s2: str, p: int, weak: bool = False) -> bool:
        assert p in [0, 1], "invalid player index"
        if p == 0:
            assert s1 in self.p1 and s2 in self.p1, "invalid strategy"
        else:
            assert s1 in self.p2 and s2 in self.p2, "invalid strategy"

        z05 = self.p1.index(s1) if p == 0 else self.p2.index(s1)
        z06 = self.p1.index(s2) if p == 0 else self.p2.index(s2)

        z01 = True
        z07 = False

        for z02 in range(len(self.payoffs)):
            if p == 0:
                z03 = self.payoffs[z05][z02].pay1
                z04 = self.payoffs[z06][z02].pay1
            else:
                z03 = self.payoffs[z02][z05].pay2
                z04 = self.payoffs[z02][z06].pay2

            if weak:
                if z03 < z04:
                    z01 = False
                    break
                elif z03 > z04:
                    z07 = True
            else:
                if z03 <= z04:
                    z01 = False
                    break

        if weak:
            return z01 and z07
        else:
            return z01

    def best_response(self, s: str, p: int) -> List[str]:
        """
        Returns the best response(s) for player p to strategy s
        made by the other player.
        Can be multiple in the case of two or more equally good responses.
        """
        assert p in [0, 1], "invalid player index"
        if p == 0:
            assert s in self.p2, "invalid strategy for player 2"
            z05 = self.p2.index(s)
            z01 = float('-inf')
            z02 = None
            for z03, z06 in enumerate(self.p1):
                z04 = self.payoffs[z03][z05].pay1
                if z04 > z01:
                    z01 = z04
                    z02 = [z06]
                elif z04 == z01:
                    assert z02 is not None
                    z02.append(z06)
        else:
            assert s in self.p1, "invalid strategy for player 1"
            z05 = self.p1.index(s)
            z01 = float('-inf')
            z02 = None
            for z03, z06 in enumerate(self.p2):
                z04 = self.payoffs[z05][z03].pay2
                if z04 > z01:
                    z01 = z04
                    z02 = [z06]
                elif z04 == z01:
                    assert z02 is not None
                    z02.append(z06)

        return z02 if z02 is not None else []