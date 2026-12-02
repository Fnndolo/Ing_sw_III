"""Architectural boundary tests enforcing Hexagonal Architecture rules."""

import ast
from pathlib import Path

DOMAIN_DIR = Path(__file__).resolve().parents[2] / "app" / "domain"
FORBIDDEN_DOMAIN_IMPORTS = {
    "fastapi",
    "starlette",
    "pydantic",
    "pydantic_settings",
    "sqlalchemy",
    "oracledb",
    "cx_Oracle",
    "redis",
    "uvicorn",
    "httpx",
    "app.adapters",
    "app.application",
    "app.config",
    "app.main",
}


def _collect_imports(file_path: Path) -> set[str]:
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
    return imports


def test_domain_layer_has_no_framework_or_adapter_dependencies() -> None:
    """Verify domain modules remain pure Python without framework imports."""
    domain_files = list(DOMAIN_DIR.rglob("*.py"))
    assert domain_files, "Domain layer must contain Python modules"

    violations: list[str] = []
    for py_file in domain_files:
        for imported in _collect_imports(py_file):
            for forbidden in FORBIDDEN_DOMAIN_IMPORTS:
                if imported == forbidden or imported.startswith(f"{forbidden}."):
                    violations.append(f"{py_file.relative_to(DOMAIN_DIR)} imports '{imported}'")

    assert not violations, "Hexagonal boundary violated:\n" + "\n".join(violations)
