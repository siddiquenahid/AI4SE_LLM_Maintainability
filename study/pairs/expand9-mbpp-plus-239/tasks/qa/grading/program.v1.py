def get_total_number_of_sequences(m, n):
    T = [[0 for _ in range(n + 1)] for _ in range(m + 1)]
    for i in range(m + 1):
        for j in range(n + 1):
            if not (i == 0 or j == 0):
                if not i < j:
                    if not j == 1:
                        T[i][j] = T[i - 1][j] + T[i // 2][j - 1]
                    else:
                        T[i][j] = i
                else:
                    T[i][j] = 0
            else:
                T[i][j] = 0
    return T[m][n]
