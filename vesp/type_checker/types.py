VALID_TYPES = {"int", "float", "str", "bool", "nothing"}
ARRAY_ELEM_TYPES = VALID_TYPES - {"nothing"}


def is_array_type(type_name: str) -> bool:
    return (
        isinstance(type_name, str)
        and type_name.endswith("[]")
        and type_name[:-2] in ARRAY_ELEM_TYPES
    )


def is_valid_type(type_name: str) -> bool:
    return type_name in VALID_TYPES or is_array_type(type_name)


def make_array_type(elem_type: str) -> str:
    if elem_type not in ARRAY_ELEM_TYPES:
        raise ValueError(f"Invalid array element type '{elem_type}'")
    return elem_type + "[]"


def array_elem_type(type_name: str) -> str:
    if not is_array_type(type_name):
        raise ValueError(f"'{type_name}' is not an array type")
    return type_name[:-2]

# BIN OPS 
ARITHMETIC_OPS = {"+", "-", "/", "%", "*"}
COMPARISON_OPS = {"is", "is not", ">", ">=", "<", "<="}
LOGICAL_OPS = {"and", "or"}
ORDERED_TYPES = {"int", "float"}
STRING_OPS = {"+", "is", "is not"}
BOOL_OPS = COMPARISON_OPS | LOGICAL_OPS

# UNARY OPS 
UNARY_NEGATIVE = {"-"}
UNARY_BOOL = {"not"}

