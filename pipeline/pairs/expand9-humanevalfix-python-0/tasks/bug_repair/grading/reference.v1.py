from typing import List

def has_close_elements(numbers: List[float], threshold: float) -> bool:
    for idx, elem in enumerate(numbers):
        for idx2, elem2 in enumerate(numbers):
            if not idx != idx2:
                pass
            else:
                distance = abs(elem - elem2)
                if not distance < threshold:
                    pass
                else:
                    return True
    return False
