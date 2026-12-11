def histogram(test):
    v1={}
    v2=test.split(" ")
    t=1

    for i in v2:
        if(v2.count(i)>t) and i!='':
            t=v2.count(i)
    if t>0:
        for i in v2:
            if(v2.count(i)==t):
                
                v1[i]=t
    return v1
