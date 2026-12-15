import ast
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = BACKEND_ROOT / "app"
DEPLOY_SCRIPT = BACKEND_ROOT.parent / "deploy" / "deploy_serverless.py"


def _iter_imports(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_services_never_import_fastapi() -> None:
    for path in (APP_ROOT / "services").rglob("*.py"):
        imports = _iter_imports(path)
        for mod in imports:
            assert not mod.startswith(("fastapi", "starlette")), f"{path} imports {mod}"


def test_api_and_services_never_import_sqlalchemy_directly() -> None:
    deps_file = APP_ROOT / "api" / "deps.py"
    for layer in ("api", "services"):
        for path in (APP_ROOT / layer).rglob("*.py"):
            imports = _iter_imports(path)
            for mod in imports:
                if path == deps_file and mod == "sqlalchemy.ext.asyncio":
                    continue
                assert not mod.startswith(("sqlalchemy", "sqlmodel")), f"{path} imports {mod}"


def test_dependency_direction_respected() -> None:
    for path in (APP_ROOT / "db").rglob("*.py"):
        for mod in _iter_imports(path):
            assert not mod.startswith(("app.infra", "app.services", "app.api")), (
                f"{path} violates db boundary by importing {mod}"
            )

    for path in (APP_ROOT / "infra").rglob("*.py"):
        for mod in _iter_imports(path):
            assert not mod.startswith(("app.services", "app.api")), (
                f"{path} violates infra boundary by importing {mod}"
            )


def test_backend_contains_no_deploy_or_seed_files() -> None:
    assert not any(BACKEND_ROOT.rglob("Dockerfile"))
    assert not any(BACKEND_ROOT.rglob("seed.py"))


def test_deploy_script_ends_with_chinese_summary() -> None:
    text = DEPLOY_SCRIPT.read_text(encoding="utf-8")
    assert "# 执行流程摘要：" in text
