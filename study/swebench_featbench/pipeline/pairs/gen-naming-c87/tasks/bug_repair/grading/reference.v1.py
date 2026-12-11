import ast

from typing import Tuple

def build_documentation(code: str) -> Tuple[str, str]:
    v1 = []
    v2 = ast.parse(code)
    def visit_FunctionDef(node: ast.FunctionDef) -> None:
        v4 = node.name
        v5 = node.args
        v6 = node.returns
        if v6 is None:
            v6 = "None"
        else:
            v6 = v6.id
        v7 = []
        for v8 in v5.args:
            v9 = v8.annotation if v8.annotation is not None else ""
            if v9 != "":
                v9 = ": " + v9.id
            v7.append(f"{v8.arg}{v9}")
        v10 = f"{v4}({', '.join(v7)}): {v6}"
        v11 = ast.get_docstring(node)
        if v11 is None:
            v11 = ""
        v1.append((v10, v11))
    for v3 in ast.walk(v2):
        if isinstance(v3, ast.FunctionDef):
            visit_FunctionDef(v3)
    
    return v1