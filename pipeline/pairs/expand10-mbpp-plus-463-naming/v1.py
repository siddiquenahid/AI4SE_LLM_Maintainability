
def max_subarray_product(arr):
	t1 = t2 = t3 = arr[0]
	for n in arr[1:]:
		t2, t3 = min(n, t2 * n, t3 * n), max(n, t2 * n, t3 * n)
		t1 = max(t1, t3)
	return t1
