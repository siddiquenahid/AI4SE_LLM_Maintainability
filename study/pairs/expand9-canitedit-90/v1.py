def dnaToRna(base):
    if not base == 'T':
        if not base == 'A':
            if not base == 'C':
                if not base == 'G':
                    pass
                else:
                    return 'C'
            else:
                return 'G'
        else:
            return 'U'
    else:
        return 'A'

def transcribe(dna):
    rna = ''
    for i in range(len(dna) - 1):
        rna += dnaToRna(dna[i])
    return rna
