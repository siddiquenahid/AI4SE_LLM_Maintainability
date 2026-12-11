from typing import List, Union

class Manager:
    def __init__(self, name: str, direct_reports: List[Union["Manager", "IC"]]):
        self.name = name
        self.team = direct_reports
    
    def find_manager_n(self, name: str, n: int) -> List[str]:
        assert n > 0
        return sorted(set(self.find_manager_n_help(name, n, [])))
    
    def find_manager_n_help(self, name: str, n: int, path: List[str]) -> List[str]:
        v1 = []
        if self.name == name and len(path) >= n:
            v1.append(path[-n])
        for v2 in self.team:
            if isinstance(v2, Manager):
                v1.extend(v2.find_manager_n_help(name, n, path + [self.name]))
            elif v2.name == name and len(path) + 1 >= n:
                v1.append((path + [self.name])[-n])
        return v1
    
class IC:
    def __init__(self, name: str):
        self.name = name