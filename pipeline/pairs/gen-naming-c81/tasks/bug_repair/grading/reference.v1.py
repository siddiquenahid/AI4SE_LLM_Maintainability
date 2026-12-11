class Node:
    def __init__(self, value: int) -> None:
        self.value = value
        self.next = None

class LinkedList:
    def __init__(self):
        self.head = None
    
    def add(self, value: int) -> None:
        if not self.head:
            self.head = Node(value)
        else:
            v1 = self.head
            while v1.next:
                v1 = v1.next
            v1.next = Node(value)
    
    def find(self, value: int) -> Node:
        v2 = self.head
        while v2:
            if v2.value == value:
                return v2
            v2 = v2.next
        return None
    
    def delete(self, value: int) -> None:
        v3 = self.head
        v4 = None
        while v3 and v3.value != value:
            v4 = v3
            v3 = v3.next
        if v3:
            if v4:
                v4.next = v3.next
            else:
                self.head = v3.next