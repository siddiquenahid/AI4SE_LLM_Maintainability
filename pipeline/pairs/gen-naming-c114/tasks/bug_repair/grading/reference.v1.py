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
    v1: List[Union[List[Action], Literal["TERM"]]] = [actions] * SIZE
    v2 = [v1] * SIZE
    # copy and reassign (hacky)
    v3 = json.dumps(v2)
    v2 = json.loads(v3)
    # set terminals
    v2[0][0] = "TERM"
    v2[SIZE-1][SIZE-1] = "TERM"

    return v2


def init_state_value() -> StateValue:
    """
    Initializes the state value for the gridworld problem.
    """
    v4: List[float] = [0.0] * SIZE
    v5 = [v4] * SIZE
    # copy and reassign (hacky)
    v6 = json.dumps(v5)
    v5 = json.loads(v6)
    return v5


def next_state(s: State, a: Action) -> State:
    """
    Produces the next state from the current state and action.
    Takes account of the boundaries of the gridworld.
    """
    i, j = s
    v7 = i
    v8 = j
    if a == "left":
        v8 = max(0, v8 - 1)
    elif a == "right":
        v8 = min(SIZE-1, v8 + 1)
    elif a == "up":
        v7 = max(0, v7 - 1)
    elif a == "down":
        v7 = min(SIZE-1, v7 + 1)

    return (v7, v8)


def value_iteration(p: Policy, v: StateValue, theta: float):
    """
    Runs value iteration to find the optimal policy and state value.
    The policy and state value are updated in place. Theta controls the
    convergence of the algorithm, where the algorithm stops when the
    maximum change in the state value is less than theta.
    """
    while True:
        v9 = 0

        for i, v10 in enumerate(p):
            for j, v11 in enumerate(v10):
                s = (i, j)
                u = v[i][j]
                if v11 != "TERM":
                    v12 = float("-inf")
                    for a in actions:
                        v13 = next_state(s, a)
                        v14, v15 = v13
                        r = -1
                        v16 = r + v[v14][v15]
                        if v16 > v12:
                            v12 = v16

                    v[i][j] = v12

                v9 = max(v9, abs(u - v[i][j]))

        if v9 < theta:
            break

    for i, v10 in enumerate(p):
        for j, v11 in enumerate(v10):
            s = (i, j)
            if v11 != "TERM":
                v17: List[Action] = []
                v12 = float("-inf")
                for a in actions:
                    v13 = next_state(s, a)
                    v14, v15 = v13
                    r = -1
                    v16 = r + v[v14][v15]
                    if v16 > v12:
                        v12 = v16
                        v17 = [a]
                    elif v16 == v12:
                        v17.append(a)
                p[i][j] = v17


def policy_str(p: Policy):
    v18 = ""
    for v19 in p:
        v20 = ""
        for v21 in v19:
            v22 = ""
            if v21 == "TERM":
                v22 = str(v21)
            else:
                for v23 in v21:
                    v22 += v23[0].upper()
            v22 += " " * max(6 - len(v22), 0)
            v20 += v22 + " | "
        v18 += v20.rstrip("| ") + "\n"

    return v18


# value iteration
policy = init_policy()
state_value = init_state_value()
value_iteration(policy, state_value, 0.001)