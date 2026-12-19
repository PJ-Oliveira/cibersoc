from __future__ import annotations

import argparse
from typing import Sequence

from .application import run_demonstration
from .charter import PRINCIPLES
from .i18n.translator import LocalizationCatalog, SupportedLocale


def build_demonstration_report(locale: SupportedLocale = SupportedLocale.ENGLISH_UK) -> str:
    translator = LocalizationCatalog(initial_locale=locale)
    workspace = run_demonstration()
    separator = "=" * 92
    lines: list[str] = [
        separator,
        translator.translate("cli.banner_title"),
        separator,
        translator.translate("cli.assumption_notice"),
        "",
        translator.translate("cli.section_charter"),
    ]
    for principle in PRINCIPLES:
        lines.append(
            translator.translate(
                "cli.charter_line",
                principle=principle.principle_id,
                refused=translator.translate(f"charter.refused.{principle.refused_failure}"),
            )
        )
    lines.append("")
    lines.append(translator.translate("cli.section_log"))
    for entry in workspace.log:
        lines.append(f"  {entry.render(translator)}")
    lines.append(separator)
    return "\n".join(lines)


def run_cli_entrypoint(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cibersoc-sim")
    parser.add_argument(
        "--locale",
        choices=[locale.value for locale in SupportedLocale],
        default=SupportedLocale.ENGLISH_UK.value,
    )
    parsed = parser.parse_args(argv)
    print(build_demonstration_report(SupportedLocale(parsed.locale)))
    return 0
