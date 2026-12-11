from typing import Dict, List


class BPETokenizerTrainer(object):
    def __init__(self, training_set: str, max_num_merges: int) -> None:
        self.max_num_merges = max_num_merges
        self.last_token_id = 0

        self.training_set_symbolized: List[str] = []
        self.lookup_table: Dict[str, int] = {}
        for z01 in training_set:
            self.training_set_symbolized.append(z01)
            if z01 not in self.lookup_table:
                self.lookup_table[z01] = self.last_token_id
                self.last_token_id += 1
    
    def merge(self, new_token_text: str) -> None:
        z02 = new_token_text
        z03: List[str] = []
        z01 = 1
        while z01 < len(self.training_set_symbolized):
            z04 = self.training_set_symbolized[z01-1] + self.training_set_symbolized[z01]
            if z04 == new_token_text:
                z03.append(z02)
                z01 += 1
                if z01 == len(self.training_set_symbolized) - 1:
                    z03.append(self.training_set_symbolized[z01])
            else:
                z03.append(self.training_set_symbolized[z01-1])
                if z01 == len(self.training_set_symbolized) - 1:
                    z03.append(self.training_set_symbolized[z01])
            z01 += 1
        self.training_set_symbolized = z03
    
    def add_next_pair(self) -> None:
        z03: Dict[str, int] = {}
        z01 = 1
        while z01 < len(self.training_set_symbolized):
            z04 = self.training_set_symbolized[z01-1] + self.training_set_symbolized[z01]
            if z04 not in z03:
                z03[z04] = 1
            else:
                z03[z04] += 1
            z01 += 1
        
        z02 = max(z03, key=z03.get)
        self.lookup_table[z02] = self.last_token_id
        self.last_token_id += 1
        self.merge(new_token_text=z02)
            
    
    def train(self) -> None:
        z01 = 0
        while z01 < self.max_num_merges and len(self.training_set_symbolized) > 1:
            self.add_next_pair()
            z01 += 1
    
    def get_lookup_table(self) -> Dict[str, int]:
        return self.lookup_table