import sys
import os

#for imports
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ast'))

from ply import yacc
from vesp.lexer.tokens import tokens
from vesp.ast.expressions import BinOp, Constant, UnaryOp, Identifier
from vesp.ast.statement import (Program, ExprStmt, AssignStmt, DisplayStmt,
                                WhileStmt, IfStmt, ElifClause, ElseClause,
                                ArrayDeclStmt, ArrayAssignStmt, ArrayAccess)
from vesp.ast.functions import Param, ReturnStmt, CallExpr, FunctionDef


class VespParser:
    def build(self):
        self.tokens = tokens
        self.parser = yacc.yacc(module=self)

    precedence = (
        ('left', 'OR'),
        ('left', 'AND'),
        ('right', 'NOT'),
        ('nonassoc', 'LT', 'LE', 'GT', 'GE', 'EQ', 'NE'),
        ('left', 'PLUS', 'MINUS'),
        ('left', 'TIMES', 'DIV', 'MOD'),
        ('right', 'UMINUS'),
    )

    def p_program(self, p):
        '''program : stmt_list'''
        p[0] = Program(p[1])

    def p_stmt_list(self, p):
        '''stmt_list : stmt_list statement
                     | statement'''
        if len(p) == 3:
            p[0] = p[1] + [p[2]]
        else:
            p[0] = [p[1]]

    def p_statement(self, p):
        '''statement : simple_stmt NEWLINE
                     | if_stmt
                     | while_stmt
                     | function_def'''
        p[0] = p[1]

    def p_simple_stmt(self, p): #what simple statement can be
        '''simple_stmt : assign_stmt
                       | display_stmt
                       | return_stmt
                       | expr_stmt'''
        p[0] = p[1]

    def p_block(self, p): #block of code
        '''block : INDENT stmt_list DEDENT'''
        p[0] = p[2]

    def p_assignment_statement(self, p): #assignment
        '''assign_stmt : KW_SET IDENT KW_TO expression'''
        p[0] = AssignStmt(p[2], p[4], p.lineno(1))

    def p_array_decl_statement(self, p): #array declaration
        '''assign_stmt : KW_SET IDENT LBRACKET INT_LIT DOTDOT expression RBRACKET KW_TO KW_NEW scalar_type KW_ARRAY'''
        if p[4] != 1:
            raise SyntaxError("Array declarations must start at index 1")
        p[0] = ArrayDeclStmt(p[2], p[6], p[10], p.lineno(1))

    def p_array_assign_statement(self, p): #array assignment
        '''assign_stmt : KW_SET IDENT LBRACKET expression RBRACKET KW_TO expression'''
        p[0] = ArrayAssignStmt(p[2], p[4], p[7], p.lineno(1))

    def p_display_statement(self, p): #print
        '''display_stmt : KW_DISPLAY expression'''
        p[0] = DisplayStmt(p[2])

    def p_return_statement(self, p): #return
        '''return_stmt : KW_RETURN expression'''
        p[0] = ReturnStmt(p[2], p.lineno(1))

    def p_expr_statement(self, p): #expression
        '''expr_stmt : expression'''
        p[0] = ExprStmt(p[1])

    def p_if_stmt(self, p): #if
        '''if_stmt : KW_IF expression KW_THEN NEWLINE block else_parts'''
        elifs, else_clause = p[6]
        p[0] = IfStmt(p[2], p[5], elifs, else_clause)

    def p_if_stmt_oneline(self, p): #if oneline
        '''if_stmt : KW_IF expression KW_THEN simple_stmt NEWLINE'''
        p[0] = IfStmt(p[2], [p[4]])

    def p_else_parts_elif(self, p): #elif
        '''else_parts : KW_ELSE KW_IF expression KW_THEN NEWLINE block else_parts'''
        inner_elifs, inner_else = p[7]
        p[0] = ([ElifClause(p[3], p[6])] + inner_elifs, inner_else)

    def p_else_parts_else(self, p): #else
        '''else_parts : KW_ELSE NEWLINE block'''
        p[0] = ([], ElseClause(p[3]))

    def p_else_parts_empty(self, p): #no else
        '''else_parts : '''
        p[0] = ([], None)

    def p_while_stmt(self, p): #while
        '''while_stmt : KW_WHILE expression KW_DO NEWLINE block'''
        p[0] = WhileStmt(p[2], p[5])

    def p_while_stmt_oneline(self, p): #while oneline
        '''while_stmt : KW_WHILE expression KW_DO simple_stmt NEWLINE'''
        p[0] = WhileStmt(p[2], [p[4]])

    def p_scalar_type(self, p): #scalar type
        '''scalar_type : TYPE_INT
                       | TYPE_FLOAT
                       | TYPE_STR
                       | TYPE_BOOL'''
        p[0] = p[1]

    def p_param_type_scalar(self, p): #scalar parameter type
        '''param_type : scalar_type'''
        p[0] = p[1]

    def p_param_type_array(self, p): #array parameter type
        '''param_type : scalar_type LBRACKET RBRACKET'''
        p[0] = p[1] + '[]'

    def p_return_type(self, p): #return type
        '''return_type : scalar_type
                       | NULL_LIT'''
        p[0] = p[1]

    def p_function_def(self, p): #function
        '''function_def : KW_FUNCTION IDENT KW_TAKE LPAREN param_list RPAREN KW_RETURN return_type NEWLINE block'''
        p[0] = FunctionDef(p[2], p[5], p[8], p[10], coord=p.lineno(1))

    def p_function_def_alt(self, p): #function format 2
        '''function_def : KW_FUNCTION KW_TAKE IDENT LPAREN param_list RPAREN KW_RETURN return_type NEWLINE block'''
        p[0] = FunctionDef(p[3], p[5], p[8], p[10], coord=p.lineno(1))

    def p_param_list(self, p): #parameter list
        '''param_list : params
                      | '''
        if len(p) == 2:
            p[0] = p[1]
        else:
            p[0] = []

    def p_params(self, p): #parameters
        '''params : params COMMA param
                  | param'''
        if len(p) == 4:
            p[0] = p[1] + [p[3]]
        else:
            p[0] = [p[1]]

    def p_param_typed(self, p): #typed parameter
        '''param : IDENT COLON param_type'''
        p[0] = Param(p[1], p[3], coord=p.lineno(1))

    def p_param_untyped(self, p): #untyped parameter
        '''param : IDENT'''
        p[0] = Param(p[1], coord=p.lineno(1))

    def p_expr_uminus(self, p):
        '''expression : MINUS expression %prec UMINUS'''
        p[0] = UnaryOp('-', p[2], p.lineno(1))

    def p_expr_not(self, p):
        '''expression : NOT expression'''
        p[0] = UnaryOp('not', p[2], p.lineno(1))

    def p_expr_number(self, p):
        '''expression : INT_LIT'''
        p[0] = Constant('int', p[1], p.lineno(1))

    def p_expr_float(self, p):
        '''expression : FLOAT_LIT'''
        p[0] = Constant('float', p[1], p.lineno(1))

    def p_expr_bool(self, p):
        '''expression : BOOL_LIT'''
        p[0] = Constant('bool', p[1], p.lineno(1))

    def p_expr_string(self, p):
        '''expression : STRING_LIT'''
        p[0] = Constant('str', p[1], p.lineno(1))

    def p_expr_null(self, p):
        '''expression : NULL_LIT'''
        p[0] = Constant('nothing', None, p.lineno(1))

    """ THE MATH """
    def p_expr_binop(self, p):
        '''expression : expression PLUS expression
                      | expression MINUS expression
                      | expression TIMES expression
                      | expression DIV expression
                      | expression MOD expression
                      | expression LT expression
                      | expression LE expression
                      | expression GT expression
                      | expression GE expression
                      | expression EQ expression
                      | expression NE expression
                      | expression AND expression
                      | expression OR expression'''
        # Sorry for shamelessly copying from lab - Jason
        p[0] = BinOp(p[2], p[1], p[3], p.lineno(1))

    def p_expr_group(self, p):
        '''expression : LPAREN expression RPAREN'''
        p[0] = p[2]

    def p_expr_call(self, p): #function call
        '''expression : IDENT LPAREN arg_list RPAREN'''
        p[0] = CallExpr(p[1], p[3], p.lineno(1))

    def p_expr_array_access(self, p): #array access
        '''expression : IDENT LBRACKET expression RBRACKET'''
        p[0] = ArrayAccess(p[1], p[3], p.lineno(1))

    def p_arg_list(self, p): #argument list
        '''arg_list : args
                    | '''
        if len(p) == 2:
            p[0] = p[1]
        else:
            p[0] = []

    def p_args(self, p): #arguments
        '''args : args COMMA expression
                | expression'''
        if len(p) == 4:
            p[0] = p[1] + [p[3]]
        else:
            p[0] = [p[1]]

    def p_expr_ident(self, p): #identifier
        '''expression : IDENT'''
        p[0] = Identifier(p[1], p.lineno(1))

    def p_error(self, p): #error
        if p:
            print("Syntax error at token %s, line %d" % (p.type, p.lineno))
        else:
            print("Syntax error at end of input")
