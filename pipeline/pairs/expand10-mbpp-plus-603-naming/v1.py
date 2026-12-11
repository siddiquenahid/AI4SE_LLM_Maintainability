
def get_ludic(n):
	t1 = []
	for i in range(1, n + 1):
		t1.append(i)
	t2 = 1
	while(t2 != len(t1)):
		t3 = t1[t2]
		t4 = t2 + t3
		while(t4 < len(t1)):
			t1.remove(t1[t4])
			t4 = t4 + t3 - 1
		t2 += 1
	return t1
