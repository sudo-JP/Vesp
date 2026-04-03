tokens = [
    # Identifiers 
    'IDENT',

    # Literals 
    'INT_LIT',
    'FLOAT_LIT',
    'STRING_LIT', 

    # Operators
    # Arithmetic
    'PLUS', 
    'MINUS', 
    'TIMES',
    'DIV', 
    'MOD',

    # Comparison
    'LT', 
    'LE',
    'GT',
    'GE',
    'NE',

    # Delimiters 
    'LPAREN',
    'RPAREN',
    'COMMA', 
    'COLON',
    'SEMICOLON',
    'LBRACKET',
    'RBRACKET', 
    'DOTDOT',

    # Indentation
    'INDENT',
    'DEDENT',
    'NEWLINE',
]

# Does not get matched by ident
reserved = {
    # Control
    'set': 'KW_SET',
    'to': 'KW_TO',
    'type': 'KW_TYPE',
    'display': 'KW_DISPLAY', 
    'while': 'KW_WHILE',
    'do': 'KW_DO',
    'if': 'KW_IF',
    'then': 'KW_THEN', 
    'else': 'KW_ELSE', 

    # Function
    'function': 'KW_FUNCTION', 
    'take': 'KW_TAKE', 
    'return': 'KW_RETURN', 

    # Type 
    'int': 'TYPE_INT',
    'float': 'TYPE_FLOAT', 
    'str': 'TYPE_STR', 
    'bool': 'TYPE_BOOL',

    # Literal
    'nothing': 'NULL_LIT',
    'true': 'BOOL_LIT',
    'false': 'BOOL_LIT',

    'is': 'EQ', 

    # Boolean
    'and': 'AND', 
    'or': 'OR',
    'not': 'NOT',

    # Array 
    'new': 'KW_NEW',
    'array': 'KW_ARRAY',
}

tokens += list(reserved.values())
tokens = sorted(set(tokens))
