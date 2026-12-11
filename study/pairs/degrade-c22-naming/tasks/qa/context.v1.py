from typing import List 

def opt(before: str, after: str):
    z05 = list(enumerate(before.split("\n")))
    z04 = len(z05)

    z03 = list(enumerate(after.split("\n")))
    z02 = len(z03)
    # OPT[N][M] is best for first n of before and m of after
    z01 = [[None] * (z02 + 1) for z06 in range(z04 + 1)]

    for z08 in range(z04 + 1):
        for z07 in range(z02 + 1):
            if z08 == 0 or z07 == 0:
                z01[z08][z07] = 0
            elif z05[z08 - 1][1] == z03[z07 - 1][1]:
                z01[z08][z07] = z01[z08 - 1][z07 - 1] + 1
            else:
                z01[z08][z07] = max(z01[z08][z07 - 1], z01[z08 - 1][z07])

    z09 = []
    z08 = z04
    z07 = z02
    while z08 > 0 and z07 > 0:
        if z05[z08 - 1][1] == z03[z07 - 1][1]:
            z09.insert(0, (*z05[z08 - 1], z03[z07 - 1][0]))
            z08 -= 1
            z07 -= 1
        else:
            if z01[z08][z07 - 1] > z01[z08 - 1][z07]:
                z07 -= 1
            else:
                z08 -= 1
    return z09


def contains_line_first(arr: List[str], line: str) -> bool:
    return len(arr) >= 1 and arr[0] == line




def create_common_line_syntax(arr: List[str], line_num: int):
    z03 = ""
    z01 = "<add>"

    for z02 in arr[1:]:
        z03 += str(line_num) + z01 + z02 + "\n"
    return z03


def create_syntax(arr: List[str], line_num: int):
    z05 = ""
    z01 = "<add>"
    z03 = "<del>"
    z02 = "<del><add>"

    if len(arr) == 0:
        return str(line_num) + z03 + "\n"
    else:
        z05 += str(line_num) + z02 + arr[0] + "\n"
        for z04 in arr[1:]:
            z05 += str(line_num) + z01 + z04 + "\n"
        return z05


def create_rel_diff(before: str, after: str):
    z11 = ""
    z12 = opt(before, after)

    # lines in after which appear in before
    z02 = list(map(lambda x: x[2], z12))
    z05 = list(map(lambda x: x[0], z12))

    z04 = before.split("\n")
    z01 = after.split("\n")

    z07 = [[] for _ in range(len(z04))]
    for z03, z09, _ in z12:
        z07[z03] = [z09]

    z06 = 0
    for z08, z10 in enumerate(z01):
        if z08 in z02:
            z06 += 1
            while z06 < len(z07) and not contains_line_first(z07[z06], z10):
                z06 += 1
        else:
            if z06 == len(z04) or len(z07[z06 + 1]) != 0:
                z07[z06].append(z10)
            else:
                z06 += 1
                z07[z06].append(z10)

    for z08, z03 in enumerate(z07):
        if z08 in z05:
            z11 += create_common_line_syntax(z03, z08 + 1)
        else:
            z11 += create_syntax(z03, z08 + 1)

    return z11[:-1]