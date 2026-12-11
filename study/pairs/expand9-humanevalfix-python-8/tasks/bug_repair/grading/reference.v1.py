from typing import List, Tuple

def sum_product(numbers: List[int]) -> Tuple[int, int]:
    _binding_02 = 0
    _binding_01 = 1
    for _binding_00 in numbers:
        _binding_02 += _binding_00
        _binding_01 *= _binding_00
    return (_binding_02, _binding_01)
