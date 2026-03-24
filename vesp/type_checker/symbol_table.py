class ParseError(Exception): pass

class SymbolTable:
    def __init__(self) -> None:
        self.scope_stack = [dict()]

    def push_scope(self):
        self.scope_stack.append(dict())

    def pop_scope(self):
        assert len(self.scope_stack) > 1
        self.scope_stack.pop()

    def declare_variable(self, name, type, line_num=None):
        """
        Add a new variable.
        Need to do duplicate variable declaration error checking.
        """
        if name in self.scope_stack[-1]:
            if type != self.scope_stack[-1][name]:
                raise ParseError(f"[line {line_num}] Redeclaring variable \"{name}\"")
        self.scope_stack[-1][name] = type

    def lookup_variable(self, name, line_num=None):
        """
        Return the type of the variable named 'name', or throw
        a ParseError if the variable is not declared in the scope.
        """
        # You should traverse through the entire scope stack
        for scope in reversed(self.scope_stack):
            if name in scope:
                return scope[name]
        raise ParseError(f"[line {line_num}] Referencing undefined variable \"{name}\"")
