import sys
import os

#for imports
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ast'))
from vesp.ir.ir import IRAssign, IRArrayAlloc, IRArrayLoad, IRArrayStore, IRBinOp, IRCall, IRConst, IRFunction, IRGoto, IRIfFalseGoto, IRIfGoto, IRLabel, IRNode, IRProgram, IRReturn, IRTemp, IRUnaryOp, IRVar

from vesp.type_checker.symbol_table import SymbolTable
from vesp.type_checker.types import ARITHMETIC_OPS, COMPARISON_OPS, LOGICAL_OPS, STRING_OPS, UNARY_BOOL, UNARY_NEGATIVE, VALID_TYPES, ORDERED_TYPES, array_elem_type, is_array_type, is_valid_type, make_array_type


class TypeCheckError(Exception):
    pass

class TypeChecker: 
    def __init__(self) -> None:
        self.type_map: dict[str, str] = {}
    # ======= Program ======= 
    # ENTRY POINT OF THE ENTIRE PROGRAM
    def check(self, program: IRProgram):
        st = SymbolTable()
        for fn in program.functions:
            self.typecheck(fn, st)
        for instr in program.top_level: 
            self.typecheck(instr, st)
        return self.type_map

    def typecheck(self, node: IRNode, st: SymbolTable | None = None):
        if st is None:
            raise TypeCheckError("No symbol table provided")
        method = 'check_' + node.__class__.__name__
        return getattr(self, method, self.generic_typecheck)(node, st)

    def generic_typecheck(self, node, st=None):
        if node is None:
            return ''
        else:
            return ''.join(self.typecheck(c, st) for c_name, c in node.children())

    def eq_type(self, t1: str, t2: str) -> bool: 
        return t1 == t2 

    def valid_type(self, t: str) -> bool: 
        return is_valid_type(t)

    def check_type_eq(self, t1: str, t2: str) -> bool:
        if not self.valid_type(t1):
            raise TypeCheckError(f"Unknown type '{t1}'")
        if not self.valid_type(t2):
            raise TypeCheckError(f"Unknown type '{t2}'")
        if t1 != t2:
            raise TypeCheckError(f"Type mismatch: expected '{t1}', got '{t2}'")
        return True

    # ======= Expressions ======= 
    def check_IRBinOp(self, node: IRBinOp, st: SymbolTable):
        left_type = self.typecheck(node.left, st)
        right_type = self.typecheck(node.right, st)

        if node.op == '+' and (left_type == 'str' or right_type == 'str'):
            result_type = 'str'
        elif {left_type, right_type} == {'int', 'float'} and node.op in ARITHMETIC_OPS | COMPARISON_OPS:
            if node.op in ARITHMETIC_OPS:
                result_type = 'float'
            else:
                result_type = 'bool'
        else:
            self.check_type_eq(left_type, right_type)

            if left_type in ORDERED_TYPES: 
                if node.op in ARITHMETIC_OPS:
                    result_type = left_type
                elif node.op in COMPARISON_OPS:
                    result_type = "bool"
                else:
                    raise TypeCheckError(f"Unknown operator '{node.op}'")
            elif left_type == 'str' and node.op in STRING_OPS:
                if node.op == '+':
                    result_type = 'str'
                else: 
                    result_type = 'bool'
            elif left_type == 'bool' and node.op in LOGICAL_OPS | {"is", "is not"}:
                result_type = "bool"
            elif left_type == 'nothing' and node.op in {"is", "is not"}:
                result_type = "bool"
            else:
                raise TypeCheckError(f"Unknown operator '{node.op}'")

        st.declare_variable(node.target.name, result_type, node.coord)
        self.type_map[node.target.name] = result_type
        return result_type

        
    def check_IRUnaryOp(self, node: IRUnaryOp, st: SymbolTable): 
        node_type = self.typecheck(node.value, st)
        if not self.valid_type(node_type):
            raise TypeCheckError(f"Invalid type {node_type}")

        if node_type in ORDERED_TYPES and node.op in UNARY_NEGATIVE: 
            result_type = node_type
        elif node_type == 'bool' and node.op in UNARY_BOOL:
            result_type = node_type
        else:
            raise TypeCheckError(f"Unknown operator '{node.op}'")

        st.declare_variable(node.target.name, result_type, node.coord)
        self.type_map[node.target.name] = result_type
        return result_type


    # ======= Functions ======= 
    def check_IRFunction(self, node: IRFunction, st: SymbolTable):
        return_type = node.return_type if node.return_type is not None else "nothing"
        if not self.valid_type(return_type):
            raise TypeCheckError(f"Unknown type '{return_type}'")

        st.declare_variable(node.name, return_type)
        self.type_map[node.name] = return_type

        st.push_scope()
        # Param declare 
        for name, param_type in node.params:
            if param_type is None:
                raise TypeCheckError(f"Missing type for parameter '{name}'")
            if not self.valid_type(param_type):
                raise TypeCheckError(f"Unknown type '{param_type}'")
            st.declare_variable(name, param_type)
            self.type_map[name] = param_type

        # Checking each instruction
        for instr in node.body:
            self.typecheck(instr, st)
        st.pop_scope()

    def check_IRCall(self, node: IRCall, st: SymbolTable):
        for arg in node.args:
            self.typecheck(arg, st)
        if node.name == "display":
            return "nothing"

        func_type = st.lookup_variable(node.name, node.coord)
        if node.target is not None:
            st.declare_variable(node.target.name, func_type, node.coord)
            self.type_map[node.target.name] = func_type
        return func_type

    def check_IRReturn(self, node: IRReturn, st: SymbolTable): 
        if node.value is None:
            return "nothing"
        return self.typecheck(node.value, st) 

    # ======= Statement ======= 
    def check_IRAssign(self, node: IRAssign, st: SymbolTable):
        val_type = self.typecheck(node.value, st)
        st.declare_variable(node.target.name, val_type, node.coord)
        self.type_map[node.target.name] = val_type
        return val_type

    def check_IRArrayAlloc(self, node: IRArrayAlloc, st: SymbolTable):
        size_type = self.typecheck(node.size, st)
        self.check_type_eq("int", size_type)

        array_type = make_array_type(node.elem_type)
        st.declare_variable(node.target.name, array_type, node.coord)
        self.type_map[node.target.name] = array_type
        return array_type

    def check_IRArrayLoad(self, node: IRArrayLoad, st: SymbolTable):
        arr_type = self.typecheck(node.array, st)
        if not is_array_type(arr_type):
            raise TypeCheckError(f"Expected array type, got '{arr_type}'")

        index_type = self.typecheck(node.index, st)
        self.check_type_eq("int", index_type)

        elem_type = array_elem_type(arr_type)
        st.declare_variable(node.target.name, elem_type, node.coord)
        self.type_map[node.target.name] = elem_type
        return elem_type

    def check_IRArrayStore(self, node: IRArrayStore, st: SymbolTable):
        arr_type = self.typecheck(node.array, st)
        if not is_array_type(arr_type):
            raise TypeCheckError(f"Expected array type, got '{arr_type}'")

        index_type = self.typecheck(node.index, st)
        self.check_type_eq("int", index_type)

        value_type = self.typecheck(node.value, st)
        elem_type = array_elem_type(arr_type)
        self.check_type_eq(elem_type, value_type)
        return elem_type

    def check_IRConst(self, node: IRConst, st: SymbolTable):
        return node.type

    def check_IRVar(self, node: IRVar, st: SymbolTable): 
        return st.lookup_variable(node.name)

    def check_IRTemp(self, node: IRTemp, st: SymbolTable):
        return st.lookup_variable(node.name)

    # ======= Branch ======= 
    # No type, nothing to check
    def check_IRLabel(self, node: IRLabel, st: SymbolTable):
        return None

    def check_IRGoto(self, node: IRGoto, st: SymbolTable):
        return None

    def check_IRIfGoto(self, node: IRIfGoto, st: SymbolTable):
        cond_type = self.typecheck(node.cond, st)
        if cond_type != 'bool':
            raise TypeCheckError(f"Condition must be bool, got {cond_type}")
        return None 

    def check_IRIfFalseGoto(self, node: IRIfFalseGoto, st: SymbolTable):
        cond_type = self.typecheck(node.cond, st)
        if cond_type != 'bool':
            raise TypeCheckError(f"Condition must be bool, got {cond_type}")
        return None


def check_types(program: IRProgram) -> dict[str, str]:
    return TypeChecker().check(program)
