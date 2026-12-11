from typing import List


class ConwaysGameOfLife:
    """
    Represents a grid of conway's game of life, where each cell is either alive or dead.
    The rules of the game are the following:
    1. Any live cell with fewer than two live neighbors dies, as if by underpopulation.
    2. Any live cell with two or three live neighbors lives on to the next generation.
    3. Any live cell with more than three live neighbors dies, as if by overpopulation.
    4. Any dead cell with exactly three live neighbors becomes a live cell, as if by reproduction.
    """

    def __init__(self, grid: List[List[int]]):
        """
        Initializes the game with a grid; 0 is dead and 1 is alive.
        """
        self.grid = grid

    def step(self):
        # initialize a fully dead grid
        z05 = [[0 for _ in z06] for z06 in self.grid]

        for z03, z06 in enumerate(self.grid):
            for z04, z02 in enumerate(z06):
                z01 = self.compute_alive_nearby_cells(z03, z04)
                if z02:
                    if z01 < 2 or z01 > 3:
                        z05[z03][z04] = 0
                    else:
                        z05[z03][z04] = 1
                else:
                    if z01 == 3:
                        z05[z03][z04] = 1

        self.grid = z05

    def compute_alive_nearby_cells(self, i: int, j: int) -> int:
        z01 = 0
        for z02 in range(i - 1, i + 2):
            for z03 in range(j - 1, j + 2):
                if z02 == i and z03 == j:
                    continue
                z01 += 1 if self.grid[z02][z03] else 0

        return z01

    def show(self) -> str:
        z01 = ""
        for z03 in self.grid:
            for z02 in z03:
                z01 += "X" if z02 else " "
            z01 += "\n"

        return z01