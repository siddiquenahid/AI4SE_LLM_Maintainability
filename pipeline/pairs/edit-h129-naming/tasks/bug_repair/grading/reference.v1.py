def minPath(grid, k):
    z04 = len(grid)
    z06 = z04 * z04 + 1
    for z02 in range(z04):
        for z03 in range(z04):
            if grid[z02][z03] == 1:
                z05 = []
                if z02 != 0:
                    z05.append(grid[z02 - 1][z03])

                if z03 != 0:
                    z05.append(grid[z02][z03 - 1])

                if z02 != z04 - 1:
                    z05.append(grid[z02 + 1][z03])

                if z03 != z04 - 1:
                    z05.append(grid[z02][z03 + 1])

                z06 = min(z05)

    z01 = []
    for z02 in range(k):
        if z02 % 2 == 0:
            z01.append(1)
        else:
            z01.append(z06)
    return z01
