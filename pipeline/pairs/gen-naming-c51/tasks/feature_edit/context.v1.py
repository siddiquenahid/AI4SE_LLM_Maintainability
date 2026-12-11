from typing import List, Union

class Manager:
    def __init__(self, name: str, direct_reports: List[Union["Manager", "IC"]]):
        self.name = name
        self.team = direct_reports
    
    def find_managers_manager(self, name: str) -> List[str]:
        v1 = []
        for v2 in self.team:
            if isinstance(v2, Manager):
                v1.extend(v2.find_managers_manager_help(name, [self.name]))
        return sorted(list(set(v1)))
    
    def find_managers_manager_help(self, name: str, path: List[str]) -> List[str]:
        v3 = []
        if self.name == name and len(path) >= 2:
            v3.append(path[-2])
        for v4 in self.team:
            if isinstance(v4, Manager):
                v3.extend(v4.find_managers_manager_help(name, path + [self.name]))
            elif v4.name == name and len(path) >= 1:
                v3.append(path[-1])
        return v3
    
class IC:
    def __init__(self, name: str):
        self.name = name