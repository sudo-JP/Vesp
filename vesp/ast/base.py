from abc import ABC, abstractmethod

class Expr(ABC): 
    @abstractmethod
    def children(self) -> tuple:
        pass
    attr_names = ()

class NodeVisitor:
    def visit(self, node, offset=0):
        """
        Visit a node by calling its specific visit method.
        Falls back to generic_visit if no specific method exists.
        """
        method = 'visit_' + node.__class__.__name__
        visitor = getattr(self, method, self.generic_visit)
        return visitor(node, offset)
    
    def generic_visit(self, node, offset=0):
        """
        Default visit method - prints node info and visits children
        """
        lead = ' ' * offset
        
        output = lead + node.__class__.__name__
        
        if node.attr_names:
            attrs = [getattr(node, n) for n in node.attr_names]
            output += ': ' + ', '.join(str(v) for v in attrs)
        
        print(output)
        
        for (child_name, child) in node.children():
            self.visit(child, offset + 2)
