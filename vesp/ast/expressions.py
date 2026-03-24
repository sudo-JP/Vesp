from typing import override
from base import Expr 

class BinOp(Expr):
    """
    Binary operation node (e.g., +, -, *, /, or, and)
    
    Attributes:
        op: The operator (string)
        left: Left operand (Node)
        right: Right operand (Node)
    """
    def __init__(self, op, left, right, coord=None) -> None:
        self.op = op
        self.left = left
        self.right = right
        self.coord = coord

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.left is not None:
            nodelist.append(('left', self.left))
        if self.right is not None:
            nodelist.append(('right', self.right))
        return tuple(nodelist)
    
    attr_names = ('op',)

class Constant(Expr):
    """
    Constant value node (numbers, strings, booleans)
    
    Attributes:
        type: Type of constant ('int', 'str', 'bool')
        value: The actual value
    """
    def __init__(self, type, value, coord=None):
        self.type = type
        self.value = value
        self.coord = coord
    
    def children(self) -> tuple:
        return ()  # Constants have no children
    
    attr_names = ('type', 'value')

class UnaryOp(Expr):
    """
    Unary operator (-1, not true, ...)

    """
    def __init__(self, op, value, coord=None) -> None:
        self.op = op 
        self.value = value
        self.coord = coord

    def children(self) -> tuple:
        lst = []
        if self.value is not None:
            lst.append(('value', self.value))
        return tuple(lst)

    attr_names = ('op', )

class Identifier(Expr):
    """
    Pretty much the same as constant, but for Identifier
    """
    def __init__(self, name, coord=None):
        self.name = name
        self.coord = coord

    def children(self) -> tuple:
        return ()

    attr_names = ('name',)
