
from collections import defaultdict
def count_Substrings(s):
    n, t1, t2 = len(s), 0, 0
    t3 = defaultdict(lambda : 0)
    t3[0] += 1
    for i in range(n):
        t2 += ord(s[i]) - ord('0')
        t1 += t3[t2 - i - 1]
        t3[t2 - i - 1] += 1
    return t1
