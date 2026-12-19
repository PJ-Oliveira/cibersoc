from __future__ import annotations

import pytest

from cibersoc.cli import build_demonstration_report, run_cli_entrypoint
from cibersoc.charter import PRINCIPLES
from cibersoc.i18n.translator import SupportedLocale


def test_report_names_every_principle_in_the_chosen_locale() -> None:
    report = build_demonstration_report(SupportedLocale.PORTUGUESE)
    for principle in PRINCIPLES:
        assert principle.principle_id in report
    assert report.startswith("=" * 92)
    assert report.endswith("=" * 92)


def test_report_contains_the_demonstration_log() -> None:
    report = build_demonstration_report()
    assert report.count("\n") > 20


def test_entrypoint_prints_the_report_and_returns_zero(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = run_cli_entrypoint(["--locale", "es"])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out.startswith("=" * 92)


def test_entrypoint_defaults_to_british_english(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli_entrypoint([]) == 0
    assert build_demonstration_report(SupportedLocale.ENGLISH_UK) in capsys.readouterr().out


def test_unsupported_locale_is_rejected(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        run_cli_entrypoint(["--locale", "fr"])
