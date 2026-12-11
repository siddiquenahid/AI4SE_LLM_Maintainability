class Fib:

    def __iter__(self):
        self.prev_prev = 0
        self.prev = 1
        return self

    def __next__(self):
        _binding_00 = self.prev + self.prev_prev
        self.prev_prev = self.prev
        self.prev = _binding_00
        return _binding_00
