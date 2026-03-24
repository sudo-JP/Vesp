from ply import lex
from .tokens import tokens, reserved

class VespLexer():
    t_ignore = ' \t'

    t_PLUS = r'\+'
    t_MINUS = r'-'
    t_TIMES = r'\*'
    t_DIV = r'/'
    t_MOD = r'%'
    t_LE = r'\<='
    t_LT = r'\<'
    t_GE = r'\>='
    t_GT = r'\>'
    t_LPAREN = r'\('
    t_RPAREN = r'\)'
    t_LBRACKET = r'\['
    t_RBRACKET = r'\]'
    t_COMMA = r','
    t_COLON = r':'
    t_ignore_SEMICOLON = r';'

    def t_STRING_LIT(self, t):
        r'"([^"\\]|\\.)*"'
        t.value = t.value[1:-1]  # remove quotes
        return t

    def t_DOTDOT(self, t):
        r'\.\.'
        return t

    # Float 
    def t_FLOAT_LIT(self, t): 
        r'\d+\.\d+'
        t.value = float(t.value)
        return t 

    # Int
    def t_INT_LIT(self, t): 
        r'\d+'
        t.value = int(t.value)
        return t


    # Identifier 
    def t_IDENT(self, t): 
        r'[a-zA-Z][a-zA-Z_0-9]*'
        t.type = reserved.get(t.value.lower(), 'IDENT')
        return t 

    def t_COMMENT(self,t): 
        r'comment:.*'
        pass

    def t_error(self, t): 
        print("Illegal character '%s'" % t.value[0])
        t.lexer.skip(1)

    def _find_node_helper(self, line): #helper function to find note:
        inside_of_string = False #if in string, ignore
        i = 0 
        while i < len(line):
            if line[i] == '"': #if string, ignore note:
                inside_of_string = not inside_of_string
            elif line[i] == '\\' and inside_of_string: #if escape character, ignore note:
                i += 1
            elif not inside_of_string and line[i:i+5].lower() == 'note:': #return index if found
                return i
            i += 1
        return -1

    def _token_init_helper(self, ttype, lineno): #helper function to creat etoken
        our_token = lex.LexToken()
        our_token.type = ttype
        our_token.value = ttype
        our_token.lineno = lineno #line number
        our_token.lexpos = 0 #offset from start
        self._tokens.append(our_token)

    def input(self, data): #helper function to format input
        self._tokens = [] 
        self._idx = 0 
        self.indent_stack = [0]
        lines = data.split('\n')

        for lineno, raw_line in enumerate(lines, 1): #for each line, get the line number and the raw line
            spaces_num = raw_line.replace('\t', '    ') #tabs to 4 spaces
            act_len = spaces_num.lstrip(' ') #strip leading spaces

            if not act_len or act_len.lower().startswith('comment:'): #check empty or comment
                continue

            indent = len(spaces_num)-len(act_len) #calculate indent

            note_pos = self._find_node_helper(act_len)
            if note_pos != -1:
                act_len = act_len[:note_pos].rstrip() #strip note:

            if not act_len: #if empty, continue
                continue

            if indent % 4 != 0: #check if indentation is a multiple of 4
                raise SyntaxError("Indentation error at line %d: indentation is not a multiple of 4" % lineno)

            if indent > self.indent_stack[-1]: #if new block, match curr indent
                while self.indent_stack[-1] < indent: #match curr indent
                    self.indent_stack.append(self.indent_stack[-1] + 4)
                    self._token_init_helper('INDENT', lineno)
            elif indent < self.indent_stack[-1]: #if end block, match curr indent
                while self.indent_stack[-1] > indent: 
                    self.indent_stack.pop()
                    self._token_init_helper('DEDENT', lineno)
                if self.indent_stack[-1] != indent: #check if dedent to unknown level
                    raise SyntaxError("Indentation error at line %d: dedent to unknown level" % lineno)

            self.lexer.input(act_len)
            self.lexer.lineno = lineno
            line_tokens = []
            while True:
                our_token = self.lexer.token()
                if not our_token:
                    break
                line_tokens.append(our_token) #add token to line tokens

            loop_index = 0
            while loop_index < len(line_tokens): #loop through line tokens
                if (line_tokens[loop_index].type == 'EQ' and loop_index + 1 < len(line_tokens) and line_tokens[loop_index + 1].type == 'NOT'):
                    line_tokens[loop_index].type = 'NE'
                    line_tokens[loop_index].value = 'is not'
                    self._tokens.append(line_tokens[loop_index])
                    loop_index += 2 #skip next token
                else:
                    self._tokens.append(line_tokens[loop_index])
                    loop_index += 1

            self._token_init_helper('NEWLINE', lineno) #add newline next_token

        while len(self.indent_stack) > 1: #pop until match curr indent
            self.indent_stack.pop()
            self._token_init_helper('DEDENT', len(lines))

    def next_token(self): #helper function to get next token
        if self._idx < len(self._tokens): #if not at end of tokens
            t = self._tokens[self._idx]
            self._idx += 1
            return t #return token
        return None

    def test(self, data): 
        self.input(data)
        while True:
            our_token = self.next_token()
            if not our_token:
                break
            print(our_token)

    def build(self, **kwargs): 
        self.tokens = tokens
        self.lexer = lex.lex(module=self, **kwargs)

