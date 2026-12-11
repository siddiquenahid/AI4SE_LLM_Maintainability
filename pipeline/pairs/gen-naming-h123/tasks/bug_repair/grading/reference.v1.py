def get_odd_collatz(n):
    if n%2==0:
        v1 = [] 
    else:
        v1 = [n]
    while n > 1:
        if n % 2 == 0:
            n = n/2
        else:
            n = n*3 + 1
            
        if n%2 == 1:
            v1.append(int(n))

    return sorted(v1)
