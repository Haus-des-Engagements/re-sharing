"""
Lending is separate from the rest of the platform: it builds on users,
organizations, providers and utils, never on bookings or resources, and only
the dashboards app, which composes the user dashboard, builds on lending.
Migrations and tests are exempt.
"""

import ast
from pathlib import Path

from django.test import SimpleTestCase

PACKAGE = Path(__file__).resolve().parents[2]
EXEMPT_DIRECTORIES = {"migrations", "tests", "__pycache__"}
FORBIDDEN_IN_LENDING = ("re_sharing.bookings", "re_sharing.resources")
MAY_IMPORT_LENDING = {"lending", "dashboards"}


def _modules(app_directory: Path):
    for path in app_directory.rglob("*.py"):
        if EXEMPT_DIRECTORIES.isdisjoint(path.relative_to(app_directory).parts):
            yield path


def _imported_modules(path: Path) -> set[str]:
    imported = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            imported.add(node.module)
    return imported


def _violations(app_directory: Path, forbidden: tuple[str, ...]) -> list[str]:
    return [
        f"{path.relative_to(PACKAGE)} imports {module}"
        for path in _modules(app_directory)
        for module in sorted(_imported_modules(path))
        if module.startswith(forbidden)
    ]


class TestLendingDependencies(SimpleTestCase):
    def test_lending_does_not_import_bookings_or_resources(self):
        assert _violations(PACKAGE / "lending", FORBIDDEN_IN_LENDING) == []

    def test_only_dashboards_imports_lending(self):
        violations = []
        for app_directory in sorted(PACKAGE.iterdir()):
            if not (app_directory / "__init__.py").exists():
                continue
            if app_directory.name in MAY_IMPORT_LENDING:
                continue
            violations += _violations(app_directory, ("re_sharing.lending",))
        assert violations == []
