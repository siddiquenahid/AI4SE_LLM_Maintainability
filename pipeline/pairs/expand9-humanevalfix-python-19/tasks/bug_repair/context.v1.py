from typing import List

def sort_numbers(numbers: str) -> str:
    _binding_00 = {'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9}
    return ' '.join([_binding_01 for _binding_01 in numbers.split(' ') if _binding_01])
