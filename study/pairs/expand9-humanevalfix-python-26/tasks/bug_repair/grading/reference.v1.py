from typing import List

def remove_duplicates(numbers: List[int]) -> List[int]:
    import collections
    _binding_00 = collections.Counter(numbers)
    return [_binding_01 for _binding_01 in numbers if _binding_00[_binding_01] <= 1]
