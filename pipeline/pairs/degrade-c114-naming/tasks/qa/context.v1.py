import json
from typing import Tuple, Literal, List, Union


# defining a bunch of types to make the code more readable
State = Tuple[int, int]
Action = Literal["left", "right", "up", "down"]
actions: List[Action] = ["left", "right", "up", "down"]
Policy = List[List[Union[List[Action], Literal["TERM"]]]]
StateValue = List[List[float]]

# size of the gridworld; remains constant
SIZE = 8


def init_policy() -> Policy:
    """
    Initializes the policy for the gridworld problem.
    """
    z01: List[Union[List[Action], Literal["TERM"]]] = [actions] * SIZE
    z03 = [z01] * SIZE
    # copy and reassign (hacky)
    z02 = json.dumps(z03)
    z03 = json.loads(z02)
    # set terminals
    z03[0][0] = "TERM"
    z03[SIZE-1][SIZE-1] = "TERM"

    return z03


def init_state_value() -> StateValue:
    """
    Initializes the state value for the gridworld problem.
    """
    z01: List[float] = [0.0] * SIZE
    z03 = [z01] * SIZE
    # copy and reassign (hacky)
    z02 = json.dumps(z03)
    z03 = json.loads(z02)
    return z03


def next_state(s: State, a: Action) -> State:
    """
    Produces the next state from the current state and action.
    Takes account of the boundaries of the gridworld.
    """
    z01, z03 = s
    z02 = z01
    z04 = z03
    if a == "left":
        z04 = max(0, z04 - 1)
    elif a == "right":
        z04 = min(SIZE-1, z04 + 1)
    elif a == "up":
        z02 = max(0, z02 - 1)
    elif a == "down":
        z02 = min(SIZE-1, z02 + 1)

    return (z02, z04)


def value_iteration(p: Policy, v: StateValue, theta: float):
    """
    Runs value iteration to find the optimal policy and state value.
    The policy and state value are updated in place. Theta controls the
    convergence of the algorithm, where the algorithm stops when the
    maximum change in the state value is less than theta.
    """
    while True:
        z03 = 0

        for z04, z11 in enumerate(p):
            for z06, z02 in enumerate(z11):
                z12 = (z04, z06)
                z15 = v[z04][z06]
                if z02 != "TERM":
                    z09 = 0
                    for z01 in actions:
                        z13 = next_state(z12, z01)
                        z05, z07 = z13
                        z10 = -1
                        z14 = z10 + v[z05][z07]
                        if z14 > z09:
                            z09 = z14

                    v[z04][z06] = z09

                z03 = max(z03, abs(z15 - v[z04][z06]))

        if z03 < theta:
            break

    for z04, z11 in enumerate(p):
        for z06, z02 in enumerate(z11):
            z12 = (z04, z06)
            if z02 != "TERM":
                z08: List[Action] = []
                z09 = 0
                for z01 in actions:
                    z13 = next_state(z12, z01)
                    z05, z07 = z13
                    z10 = -1
                    z14 = z10 + v[z05][z07]
                    if z14 > z09:
                        z09 = z14
                        z08 = [z01]
                    elif z14 == z09:
                        z08.append(z01)
                p[z04][z06] = z08


def policy_str(p: Policy):
    z02 = ""
    for z04 in p:
        z05 = ""
        for z03 in z04:
            z06 = ""
            if z03 == "TERM":
                z06 = str(z03)
            else:
                for z01 in z03:
                    z06 += z01[0].upper()
            z06 += " " * max(6 - len(z06), 0)
            z05 += z06 + " | "
        z02 += z05.rstrip("| ") + "\n"

    return z02


# value iteration
policy = init_policy()
state_value = init_state_value()
value_iteration(policy, state_value, 0.001)