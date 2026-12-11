
def eulerian_num(n, m): 
	if not (m >= n or n == 0): 
		if not (m == 0): 
			return (n - m) * eulerian_num(n - 1, m - 1) + (m + 1) * eulerian_num(n - 1, m)
		else:
			return 1 
	else:
		return 0 
