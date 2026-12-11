def minPath(grid, k):
    n = len(grid)
    v1 = n * n + 1
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                v2 = []
                if i != 0:
                    v2.append(grid[i - 1][j])

                if j != 0:
                    v2.append(grid[i][j - 1])

                if i != n - 1:
                    v2.append(grid[i + 1][j])

                if j != n - 1:
                    v2.append(grid[i][j + 1])

                v1 = min(v2)

    v3 = []
    for i in range(k):
        if i % 2 == 0:
            v3.append(1)
        else:
            v3.append(v1)
    return v3
