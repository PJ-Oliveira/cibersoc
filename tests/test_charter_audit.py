from __future__ import annotations

from pathlib import Path

import pytest

from cibersoc.audit import (
    _REQUIRED_RELATIVE_PATHS,
    audit_clean_code_compliance,
    audit_project_integrity,
    build_localized_architectural_charter,
)
from cibersoc.charter import PRINCIPLES, principle_by_id
from cibersoc.i18n.translator import LocalizationCatalog, SupportedLocale

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def write(root: Path, relative: str, text: str = "x = 1\n") -> None:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def populate_required(root: Path) -> None:
    for relative in _REQUIRED_RELATIVE_PATHS:
        write(root, relative, "content\n")


class TestCharter:
    def test_every_principle_is_translated_in_the_chosen_locale(self) -> None:
        catalogue = LocalizationCatalog(initial_locale=SupportedLocale.PORTUGUESE)
        charter = build_localized_architectural_charter(catalogue)
        assert [identifier for identifier, _ in charter.principles] == [p.principle_id for p in PRINCIPLES]
        for _, refusal in charter.principles:
            assert refusal and not refusal.startswith("charter.")

    def test_implementation_references_name_each_principle(self) -> None:
        charter = build_localized_architectural_charter(LocalizationCatalog())
        assert len(charter.implementation_references) == len(PRINCIPLES)
        assert charter.implementation_references[0].startswith("P01: ")

    def test_principle_lookup_returns_and_refuses(self) -> None:
        assert principle_by_id("P05").refused_failure == "voting"
        with pytest.raises(KeyError, match="P99"):
            principle_by_id("P99")

    def test_refusal_keys_exist_in_every_catalogue(self) -> None:
        catalogue = LocalizationCatalog()
        for principle in PRINCIPLES:
            assert f"charter.refused.{principle.refused_failure}" in catalogue.available_keys


class TestCleanCodeAudit:
    def test_comments_are_reported_with_their_line(self, tmp_path: Path) -> None:
        write(tmp_path, "pkg/mod.py", "value = 1\n# a comment\n")
        report = audit_clean_code_compliance(tmp_path)
        assert report.python_files_scanned == 1
        assert report.comment_violations == ("pkg/mod.py:2",)
        assert not report.is_compliant

    def test_docstrings_on_module_class_and_function_are_reported(self, tmp_path: Path) -> None:
        source = (
            '"""module doc"""\n'
            "class Thing:\n"
            '    """class doc"""\n'
            "    def run(self) -> None:\n"
            '        """method doc"""\n'
            "        return None\n"
            "async def fetch() -> None:\n"
            '    """async doc"""\n'
        )
        write(tmp_path, "pkg/mod.py", source)
        report = audit_clean_code_compliance(tmp_path)
        assert sorted(report.docstring_violations) == ["pkg/mod.py:1", "pkg/mod.py:3", "pkg/mod.py:5", "pkg/mod.py:8"]
        assert not report.is_compliant

    def test_clean_tree_is_compliant(self, tmp_path: Path) -> None:
        write(tmp_path, "pkg/mod.py", "def run() -> int:\n    return 1\n")
        write(tmp_path, "README.md", "# not python, ignored\n")
        report = audit_clean_code_compliance(tmp_path)
        assert report.python_files_scanned == 1
        assert report.is_compliant

    def test_excluded_directories_and_files_are_skipped(self, tmp_path: Path) -> None:
        write(tmp_path, ".venv/lib/bad.py", "# comment\n")
        write(tmp_path, "__pycache__/bad.py", "# comment\n")
        write(tmp_path, "uv.lock", "# not scanned\n")
        write(tmp_path, "pkg/good.py", "x = 1\n")
        report = audit_clean_code_compliance(tmp_path)
        assert report.python_files_scanned == 1
        assert report.is_compliant

    def test_missing_root_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError, match="not found"):
            audit_clean_code_compliance(tmp_path / "absent")

    def test_the_real_project_is_compliant(self) -> None:
        report = audit_clean_code_compliance(PROJECT_ROOT)
        assert report.comment_violations == ()
        assert report.docstring_violations == ()
        assert report.is_compliant


class TestProjectIntegrity:
    def test_complete_tree_is_self_contained(self, tmp_path: Path) -> None:
        populate_required(tmp_path)
        report = audit_project_integrity(tmp_path)
        assert report.is_self_contained
        assert report.missing_required_paths == ()
        assert report.documentation_locales_verified == ("en-GB", "pt", "es")

    def test_empty_file_counts_as_missing(self, tmp_path: Path) -> None:
        populate_required(tmp_path)
        (tmp_path / "LICENSE").write_text("", encoding="utf-8")
        report = audit_project_integrity(tmp_path)
        assert report.missing_required_paths == ("LICENSE",)
        assert not report.is_self_contained

    def test_missing_locale_manual_drops_that_locale_from_verified(self, tmp_path: Path) -> None:
        populate_required(tmp_path)
        (tmp_path / "docs/pt/02_GUIA_DA_INTERFACE_UI.md").unlink()
        report = audit_project_integrity(tmp_path)
        assert "docs/pt/02_GUIA_DA_INTERFACE_UI.md" in report.missing_required_paths
        assert report.documentation_locales_verified == ("en-GB", "es")

    def test_missing_root_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            audit_project_integrity(tmp_path / "absent")

    def test_the_real_project_is_self_contained(self) -> None:
        report = audit_project_integrity(PROJECT_ROOT)
        assert report.is_self_contained, report.missing_required_paths
