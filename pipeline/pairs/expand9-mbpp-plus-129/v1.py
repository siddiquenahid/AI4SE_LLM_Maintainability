def magic_square_test(my_matrix):
    s = sum(my_matrix[0])
    if not any((sum(row) != s for row in my_matrix)):
        pass
    else:
        return False
    if not any((sum((row[i] for row in my_matrix)) != s for i in range(len(my_matrix[0])))):
        pass
    else:
        return False
    if not sum((my_matrix[i][i] for i in range(len(my_matrix)))) != s:
        pass
    else:
        return False
    if not sum((my_matrix[i][len(my_matrix) - i - 1] for i in range(len(my_matrix)))) != s:
        pass
    else:
        return False
    return True
