from typing import override
from base import Expr

class Param(Expr):
    """
    Function parameter node.

    Attributes:
        name: Parameter name (string or Identifier-like node)
        type: Optional type annotation (string, e.g. 'int', 'bool')
    """
    def __init__(self, name, type=None, coord=None) -> None:
        self.name = name
        self.type = type
        self.coord = coord

    @override
    def children(self) -> tuple:
        # Keep it simple: params are usually leaf-ish in this project.
        # If later you represent name/type as nodes, you can add them here.
        return ()

    attr_names = ('name', 'type')


class ReturnStmt(Expr):
    """
    Return statement node.

    Attributes:
        expr: Expression being returned (Node or None)
    """
    def __init__(self, expr=None, coord=None) -> None:
        self.expr = expr
        self.coord = coord

    @override
    def children(self) -> tuple:
        nodelist = []
        if self.expr is not None:
            nodelist.append(('expr', self.expr))
        return tuple(nodelist)

    attr_names = ()


class CallExpr(Expr):
    """
    Function call expression node.

    Attributes:
        name: Function name (string or Identifier-like node)
        args: List of argument expressions (list[Node])
    """
    def __init__(self, name, args=None, coord=None) -> None:
        self.name = name
        self.args = args if args is not None else []
        self.coord = coord

    @override
    def children(self) -> tuple:
        nodelist = []
        for i, arg in enumerate(self.args):
            if arg is not None:
                nodelist.append((f'arg[{i}]', arg))
        return tuple(nodelist)

    attr_names = ('name',)


class FunctionDef(Expr):
    """
    Function definition node.

    Example (from Sprint 0):
        function take add(a, b) return int
            return a + b

    Attributes:
        name: Function name (string or Identifier-like node)
        params: List of Param nodes
        return_type: Return type (string, e.g. 'int', 'nothing')
        body: List of statements/expressions (list[Node])
    """
    def __init__(self, name, params=None, return_type=None, body=None, coord=None) -> None:
        self.name = name
        self.params = params if params is not None else []
        self.return_type = return_type
        self.body = body if body is not None else []
        self.coord = coord

    @override
    def children(self) -> tuple:
        nodelist = []

        for i, p in enumerate(self.params):
            if p is not None:
                nodelist.append((f'param[{i}]', p))

        for i, stmt in enumerate(self.body):
            if stmt is not None:
                nodelist.append((f'body[{i}]', stmt))

        return tuple(nodelist)

    attr_names = ('name', 'return_type')
