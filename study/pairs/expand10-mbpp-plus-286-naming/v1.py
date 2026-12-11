
def max_sub_array_sum_repeated(a, n, k): 
	t1 = a * k
	t2 = 0	# dp[i-1]
	t3 = t1[0]
	for n in t1:
		t2 = max(t2 + n, n)
		t3 = max(t2, t3)
	return t3
