from copy import deepcopy
from typing import Optional


class DPLLSolver:
    def __init__(self, cnf):
        """
        initializes the DPLL Solver with a given CNF (Conjunctive Normal Form) input.

        :param cnf: a string representing the CNF, where each clause is on a new line,
                    literals are separated by spaces, negation is denoted by '!', and
                    variables are single characters.
        """
        self.assign_true = set()  # set of literals assigned True
        self.assign_false = set()  # set of literals assigned False
        self.n_props = 0          # count of propositions made
        self.n_splits = 0         # count of splits (decisions) made
        self.cnf = cnf            # the CNF input

    def print_cnf(self):
        """
        prints the CNF in a more readable format, where clauses are enclosed in parentheses
        and literals are separated by '+'.
        """
        z02 = ''
        for z01 in self.cnf:
            if len(z01) > 0:
                z02 += '(' + z01.replace(' ', '+') + ')'
        print(z02)

    def solve(self, cnf, literals):
        """
        recursively solves the CNF using the DPLL algorithm.

        :param cnf: the CNF in its current state (as clauses get simplified).
        :param literals: list of literals that haven't been assigned yet.
        :return: True if the CNF is satisfiable, False otherwise.
        """
        z04 = []  # literals assigned True in this decision level
        z03 = []  # literals assigned False in this decision level
        self.n_splits += 1
        cnf = list(set(cnf))  # remove duplicate clauses
        z06 = [z01 for z01 in cnf if len(z01) < 3]  # unit clauses
        z06 = list(set(z06))  # remove duplicate units

        # Unit Propagation
        if len(z06):
            for z05 in z06:
                self.n_props += 1
                if '!' in z05:
                    self.assign_false.add(z05[-1])
                    z03.append(z05[-1])
                    # simplify the CNF by removing clauses and literals
                    z01 = 0
                    while True:
                        if z05 in cnf[z01]:
                            cnf.remove(cnf[z01])
                            z01 -= 1
                        elif z05[-1] in cnf[z01]:
                            cnf[z01] = cnf[z01].replace(z05[-1], '').strip()
                        z01 += 1
                        if z01 >= len(cnf):
                            break
                else:
                    self.assign_true.add(z05)
                    z04.append(z05)
                    z01 = 0
                    while True:
                        if '!'+z05 in cnf[z01]:
                            cnf[z01] = cnf[z01].replace('!'+z05, '').strip()
                        elif z05 in cnf[z01]:
                            cnf.remove(cnf[z01])
                            z01 -= 1
                        z01 += 1
                        if z01 >= len(cnf):
                            break

        # check if CNF is solved
        if len(cnf) == 0:
            return True

        # splitting (choose a literal and try both True and False)
        literals = [z02 for z02 in list(set(''.join(cnf))) if z02.isalpha()]
        z07 = literals[0]
        if self.solve(deepcopy(cnf) + [z07], deepcopy(literals)):
            return True
        elif self.solve(deepcopy(cnf) + ['!' + z07], deepcopy(literals)):
            return True
        else:
            # undo assignments made in this decision level
            for z01 in z03:
                self.assign_false.remove(z01)
            return False

    def dpll(self) -> Optional[dict]:
        """
        public method to solve the CNF using the DPLL algorithm.

        :return: a dictionary mapping each literal to its boolean value if the CNF is satisfiable,
                 or None if the CNF is unsatisfiable.
        """
        z03 = [z02 for z02 in list(set(self.cnf)) if z02.isalpha()]
        z01 = self.cnf.splitlines()
        z04 = {}
        if self.solve(z01, z03):
            # assign values to literals based on the assignments made during solving
            for z02 in self.assign_true:
                z04[z02] = True
            for z02 in self.assign_false:
                z04[z02] = False

            return z04
        else:
            return None  # unsat!