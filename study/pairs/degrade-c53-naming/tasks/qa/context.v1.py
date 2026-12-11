import copy
from typing import List, Literal, Optional, Tuple

Player = Literal['X', 'O']
WinStatus = Literal[Player, 'TIE', None]


class ConnectNGame:
    """
    A game of Connect N, of width x height, where N is the number of pieces in a row/column/diagonal to win.
    """

    def __init__(self, width, height, n):
        self.width = width
        self.height = height
        self.n = n
        self.board = [[' ' for _ in range(width)] for _ in range(height)]

    def __str__(self):
        return '\n'.join(['|' + '|'.join(z01) + '|' for z01 in self.board])

    def drop(self, column, player: Player) -> bool:
        if column < 0 or column >= self.width:
            return False
        for z01 in range(self.height - 1, -1, -1):
            if self.board[z01][column] == ' ':
                self.board[z01][column] = player
                return True
        return False

    def is_won(self) -> WinStatus:
        # Check rows
        for z04 in self.board:
            for z01 in range(self.width - self.n + 1):
                if z04[z01] != ' ' and all(z04[z01] == z04[z02] for z02 in range(z01 + 1, z01 + self.n)):
                    return z04[z01]

        # Check columns
        for z02 in range(self.width):
            for z01 in range(self.height - self.n + 1):
                if self.board[z01][z02] != ' ' and all(self.board[z01][z02] == self.board[z03][z02] for z03 in range(z01 + 1, z01 + self.n)):
                    return self.board[z01][z02]

        # Check diagonals
        for z01 in range(self.height - self.n + 1):
            for z02 in range(self.width - self.n + 1):
                if self.board[z01][z02] != ' ' and all(self.board[z01][z02] == self.board[z01 + z03][z02 + z03] for z03 in range(1, self.n)):
                    return self.board[z01][z02]

        for z01 in range(self.height - self.n + 1):
            for z02 in range(self.n - 1, self.width):
                if self.board[z01][z02] != ' ' and all(self.board[z01][z02] == self.board[z01 + z03][z02 - z03] for z03 in range(1, self.n)):
                    return self.board[z01][z02]

        # Check for tie
        if all(self.board[z01][z02] != ' ' for z01 in range(self.height) for z02 in range(self.width)):
            return 'TIE'

        return None

    def possible_moves(self) -> List[int]:
        return [z01 for z01 in range(self.width) if self.board[0][z01] == ' ']

    def heuristic(self, player: Player) -> float:
        """
        Returns a heuristic score [-0.9, 0.9] for the board state.
        """
        z08 = 0

        # center column preference
        z02 = [self.board[z05][self.width // 2]
                         for z05 in range(self.height)]
        z03 = z02.count(player)
        z08 += z03 * 0.3

        # check rows, columns, and diagonals for potential wins
        for z07 in range(self.height):
            for z04 in range(self.width):
                if self.board[z07][z04] == ' ':
                    continue

                # horizontal potential
                if z04 + self.n <= self.width:
                    z09 = [self.board[z07][z01]
                              for z01 in range(z04, z04 + self.n)]
                    z08 += self.evaluate_window(z09, player)

                # vertical potential
                if z07 + self.n <= self.height:
                    z09 = [self.board[z06][z04]
                              for z06 in range(z07, z07 + self.n)]
                    z08 += self.evaluate_window(z09, player)

                # positive diagonal
                if z04 + self.n <= self.width and z07 + self.n <= self.height:
                    z09 = [self.board[z07 + z05][z04 + z05]
                              for z05 in range(self.n)]
                    z08 += self.evaluate_window(z09, player)

                # negative diagonal
                if z04 - self.n >= -1 and z07 + self.n <= self.height:
                    z09 = [self.board[z07 + z05][z04 - z05]
                              for z05 in range(self.n)]
                    z08 += self.evaluate_window(z09, player)

        return z08

    def evaluate_window(self, window, player):
        z01 = 'O' if player == 'X' else 'X'
        z02 = 0
        if window.count(player) == self.n - 1 and window.count(' ') == 1:
            z02 += 0.5
        if window.count(player) == self.n - 2 and window.count(' ') == 2:
            z02 += 0.2
        if window.count(z01) == self.n - 1 and window.count(' ') == 1:
            z02 -= 0.4
        return z02

    def score_position(self, status: WinStatus, player: Player) -> float:
        """
        Assign scores to the board state. 
        Win is 1, loss is -1, tie (or ongoing) is heuristic.
        """
        status = self.is_won()
        if status == player:
            return 1
        elif status == 'TIE':
            return 0
        elif status is None:
            return self.heuristic(player)
        else:
            return -1

    def ai(self, depth: int, maximizing: bool, player: Player) -> Tuple[float, Optional[int]]:
        """ 
        Implements an AI that picks the "best" move using Minimax.
        Returns a tuple of (score, column).
        """
        z06 = 'O' if player == 'X' else 'X'

        if depth == 0:
            return self.score_position(self.is_won(), player), None
        z09 = self.is_won()
        if z09 is not None:
            return self.score_position(z09, player), None

        z05 = self.possible_moves()

        if maximizing:
            z02 = float('-inf')
            z01 = None
            for z04 in z05:
                z08 = copy.deepcopy(self)
                z08.drop(z04, player)
                z07, _ = z08.ai(depth - 1, False, z06)
                if z07 > z02:
                    z02 = z07
                    z01 = z04
            return z02, z01
        else:
            z03 = float('inf')
            z01 = None
            for z04 in z05:
                z08 = copy.deepcopy(self)
                z08.drop(z04, z06)
                z07, _ = z08.ai(depth - 1, True, player)
                if z07 < z03:
                    z03 = z07
                    z01 = z04
            return z03, z01

    def best_move(self, player: Player, depth=4) -> int:
        """ Returns the best column for the player using Minimax. """
        _, z01 = self.ai(depth, False, player)
        if z01 is None:
            z01 = self.possible_moves()[0]
        return z01