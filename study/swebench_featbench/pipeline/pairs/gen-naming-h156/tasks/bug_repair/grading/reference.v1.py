def int_to_mini_roman(number):
    v1 = [1, 4, 5, 9, 10, 40, 50, 90,  
           100, 400, 500, 900, 1000] 
    v2 = ["I", "IV", "V", "IX", "X", "XL",  
           "L", "XC", "C", "CD", "D", "CM", "M"] 
    i = 12
    v3 = ''
    while number: 
        v4 = number // v1[i] 
        number %= v1[i] 
        while v4: 
            v3 += v2[i] 
            v4 -= 1
        i -= 1
    return v3.lower()
