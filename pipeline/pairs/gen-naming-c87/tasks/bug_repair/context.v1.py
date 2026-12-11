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
            v7.append(f"{v8.arg}: {v8.annotation}")
        v9 = f"{v4}({', '.join(v7)}): {v6}"
        v10 = ast.get_docstring(node)
        if v10 is None:
            v10 = ""
        v1.append((v9, v10))
    for v3 in ast.walk(v2):
        if isinstance(v3, ast.FunctionDef):
            visit_FunctionDef(v3)
    
    return v1