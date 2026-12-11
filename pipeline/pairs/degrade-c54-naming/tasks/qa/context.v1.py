from abc import ABC
from abc import abstractmethod
from typing import List, Tuple

class Strategy(ABC):
    @abstractmethod
    def returnMove(self, board: List[List[bool]]) -> Tuple[int, int]:
        '''Returns a tuple(row, column) which indicates where to move 
           in a 3x3 grid.'''
        pass

class CornerStrategy(Strategy):
    def returnMove(self, board: List[List[bool]]) -> Tuple[int, int]:
        if board[0][0] == None:
            return (0, 0)
        elif board[0][2] == None:
            return (0, 2)
        elif board[2][0] == None:
            return (2, 0)
        elif board[2][2] == None:
            return (2, 2)
        else:
            raise Exception
        
class Game:
    def __init__(self, player1: Strategy, player2: Strategy):
        self.playerOne = player1
        self.playerTwo = player2
        self.board = [[None for _ in range(3)] for _ in range(3)]

    def player1Won(self):
        z02 = True
        while not self.playerXWon(True) and not self.playerXWon(False) and not self.gameOver():
             z03 = self.playerOne if z02 else self.playerTwo
             z01 = z03.returnMove(self.board)
             self.board[z01[0]][z01[1]] = z02
             z02 = not z02
        if self.gameOver():
            return False
        else:
            return self.playerXWon(True)


    def gameOver(self):
        for z02 in self.board:
            for z01 in z02:
                if z01 == None:
                    return False
        return True
    
    def playerXWon(self, x: bool):
        for z02 in range(3):
            if self.rowNX(z02, x):
                return True
        for z02 in range(3):
            if self.colNX(z02, x):
                return True
        z01 = self.board[0][0] == x and self.board[1][1] == x and self.board[2][2] == x
        z03 = self.board[2][0] == x and self.board[1][1] == x and self.board[0][2] == x
        return z01 or z03
    


    def rowNX(self, n: int, x: bool):
        for z01 in self.board[n]:
            if z01 != x:
                return False
        return True
    def colNX(self, n: int, x: bool):
        for z01 in self.board:
            if z01[n] != x:
                return False
        return True