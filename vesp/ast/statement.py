from typing import override
from base import Expr


class Program(Expr):
    """
    Top-level program node.

    Attributes:
        statements: List of statements / expressions at top-level.
    """
    def __init__(self, statements=None) -> None:
        self.statements = statements if statements is not None else []

    @override
    def children(self) -> tuple:
        nodelist = []
        for i, stmt in enumerate(self.statements):
            if stmt is not None:
                nodelist.append((f'stmt[{i}]', stmt))
        return tuple(nodelist)

    attr_names = ()



class ExprStmt(Expr):
    """
    Expression used as a statement (e.g. a function call on its own line).

    Attributes:
        expr: Expression node.
    """
    def __init__(self, expr) -> None:
        self.expr = expr

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.expr is not None:
            nodelist.append(('expr', self.expr))
        return tuple(nodelist)

    attr_names = ()


class AssignStmt(Expr):
    """
    Assignment statement node.

    Syntax: set <name> to <expression>

    Attributes:
        name: Variable name (string)
        expr: Expression being assigned (Node)
    """
    def __init__(self, name, expr, coord=None) -> None:
        self.name = name
        self.expr = expr
        self.coord = coord

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.expr is not None:
            nodelist.append(('expr', self.expr))
        return tuple(nodelist)

    attr_names = ('name',)


class DisplayStmt(Expr):
    """
    Display statement node.

    Syntax: display <expression>

    Attributes:
        expr: Expression to display.
    """
    def __init__(self, expr) -> None:
        self.expr = expr

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.expr is not None:
            nodelist.append(('expr', self.expr))
        return tuple(nodelist)

    attr_names = ()


class WhileStmt(Expr):
    """
    While loop statement node.

    Syntax: while <condition> do <suite>

    Attributes:
        cond: Condition expression node.
        body: List of statements in the loop body.
    """
    def __init__(self, cond, body=None) -> None:
        self.cond = cond
        self.body = body if body is not None else []

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.cond is not None:
            nodelist.append(('cond', self.cond))
        for i, stmt in enumerate(self.body):
            if stmt is not None:
                nodelist.append((f'body[{i}]', stmt))
        return tuple(nodelist)

    attr_names = ()


class ElifClause(Expr):
    """
    Else-if clause node (used inside IfStmt).

    Syntax: else if <condition> then <suite>

    Attributes:
        cond: Condition expression node.
        body: List of statements for this clause.
    """
    def __init__(self, cond, body=None) -> None:
        self.cond = cond
        self.body = body if body is not None else []

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.cond is not None:
            nodelist.append(('cond', self.cond))
        for i, stmt in enumerate(self.body):
            if stmt is not None:
                nodelist.append((f'body[{i}]', stmt))
        return tuple(nodelist)

    attr_names = ()


class ElseClause(Expr):
    """
    Else clause node (used inside IfStmt).

    Syntax: else <suite>

    Attributes:
        body: List of statements for the else branch.
    """
    def __init__(self, body=None) -> None:
        self.body = body if body is not None else []

    @override
    def children(self) -> tuple:
        nodelist = []
        for i, stmt in enumerate(self.body):
            if stmt is not None:
                nodelist.append((f'body[{i}]', stmt))
        return tuple(nodelist)

    attr_names = ()


class IfStmt(Expr):
    """
    If statement node.

    Syntax:
        if <cond> then <suite>
        (else if <cond> then <suite>)*
        (else <suite>)?

    Attributes:
        cond: Condition expression node for the if-branch.
        then_body: List of statements for the if-branch.
        elifs: List of ElifClause nodes.
        else_clause: ElseClause node or None.
    """
    def __init__(self, cond, then_body=None, elifs=None, else_clause=None) -> None:
        self.cond = cond
        self.then_body = then_body if then_body is not None else []
        self.elifs = elifs if elifs is not None else []
        self.else_clause = else_clause

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.cond is not None:
            nodelist.append(('cond', self.cond))

        for i, stmt in enumerate(self.then_body):
            if stmt is not None:
                nodelist.append((f'then[{i}]', stmt))

        for i, clause in enumerate(self.elifs):
            if clause is not None:
                nodelist.append((f'elif[{i}]', clause))

        if self.else_clause is not None:
            nodelist.append(('else', self.else_clause))

        return tuple(nodelist)

    attr_names = ()

# ======= ARRAY ======= 

class ArrayDeclStmt(Expr): 
    """
    Array declaration statement

    set arr[1..100] to new int array
    """
    def __init__(self, name, size: Expr, type, coord=None) -> None:
        self.name = name 
        self.size = size
        self.type = type
        self.coord = coord

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.size is not None: 
            nodelist.append(('size', self.size))
        return tuple(nodelist)

    attr_names = ('name', 'type',)


class ArrayAssignStmt(Expr):
    """
    Assign statement

    set a[1] to 5 
    """
    def __init__(self, name, index: Expr, expr: Expr, coord=None) -> None:
        self.name = name 
        self.index = index 
        self.expr = expr 
        self.coord = coord

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.index is not None: 
            nodelist.append(('index', self.index))
        if self.expr is not None: 
            nodelist.append(('expr', self.expr))
        return tuple(nodelist)
    
    attr_names = ('name', )

class ArrayAccess(Expr):
    def __init__(self, name, index: Expr, coord=None) -> None:
        self.name = name 
        self.index = index
        self.coord = coord

    @override 
    def children(self) -> tuple:
        nodelist = []
        if self.index is not None: 
            nodelist.append(('index', self.index))
        return tuple(nodelist)

    attr_names = ('name', )

