    while temp: 
        if not (temp & 1): 
            pos = count      
        count += 1
        temp >>= 1
