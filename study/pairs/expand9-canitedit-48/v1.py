from typing import List

def max_sublstay_sum(lst: List[int]) -> int:
    _binding_02 = lst[0]
    _binding_00 = lst[0]
    for _binding_01 in range(1, len(lst)):
        _binding_00 = max(lst[_binding_01], _binding_00 + lst[_binding_01])
        _binding_02 = max(_binding_02, _binding_00)
    return _binding_02
