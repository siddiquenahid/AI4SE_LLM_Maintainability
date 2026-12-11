from typing import List

def all_prefixes(string: str) -> List[str]:
    _binding_01 = []
    for _binding_00 in range(len(string)):
        _binding_01.append(string[:_binding_00 + 1])
    return _binding_01
