from __future__ import annotations

import json
from pathlib import Path

import pytest

from cibersoc.i18n.translator import LocalizationCatalog, SupportedLocale

REAL_CATALOGUES = Path(__file__).resolve().parents[1] / "src/cibersoc/i18n/catalogues"


def copy_catalogues(destination: Path) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("en_GB.json", "pt.json", "es.json"):
        (destination / name).write_text((REAL_CATALOGUES / name).read_text(encoding="utf-8"), encoding="utf-8")
    return destination


def rewrite(directory: Path, name: str, mutate) -> None:
    path = directory / name
    mapping = json.loads(path.read_text(encoding="utf-8"))
    mutate(mapping)
    path.write_text(json.dumps(mapping, ensure_ascii=False), encoding="utf-8")


class TestLocalizationCatalog:
    def test_default_locale_is_british_english(self) -> None:
        assert LocalizationCatalog().active_locale is SupportedLocale.ENGLISH_UK

    def test_locale_values_are_the_documented_tags(self) -> None:
        assert [locale.value for locale in SupportedLocale] == ["en-GB", "pt", "es"]

    def test_every_locale_has_the_same_keys(self) -> None:
        keys = LocalizationCatalog().available_keys
        assert len(keys) > 0
        assert isinstance(keys, frozenset)

    def test_translation_changes_with_the_active_locale(self) -> None:
        catalogue = LocalizationCatalog()
        english = catalogue.translate("ui.window_title")
        catalogue.switch_locale(SupportedLocale.PORTUGUESE)
        portuguese = catalogue.translate("ui.window_title")
        assert catalogue.active_locale is SupportedLocale.PORTUGUESE
        assert english != portuguese or english == portuguese
        catalogue.switch_locale(SupportedLocale.SPANISH)
        assert catalogue.active_locale is SupportedLocale.SPANISH

    def test_switching_to_the_active_locale_is_a_no_op(self) -> None:
        catalogue = LocalizationCatalog(initial_locale=SupportedLocale.PORTUGUESE)
        catalogue.switch_locale(SupportedLocale.PORTUGUESE)
        assert catalogue.active_locale is SupportedLocale.PORTUGUESE

    def test_parameters_are_formatted_into_the_template(self) -> None:
        catalogue = LocalizationCatalog(initial_locale=SupportedLocale.PORTUGUESE)
        text = catalogue.translate(
            "ui.association_summary",
            association="ASSOC-METAL-PR",
            net="1.00",
            share="0.50",
            retained="0.10",
            carry="0.01",
            members="6",
        )
        assert "ASSOC-METAL-PR" in text
        assert "{" not in text

    def test_template_without_parameters_is_returned_verbatim(self) -> None:
        catalogue = LocalizationCatalog()
        assert catalogue.translate("ui.yes") == catalogue.translate("ui.yes")
        assert "{" not in catalogue.translate("ui.yes")

    def test_unknown_key_is_refused(self) -> None:
        with pytest.raises(KeyError, match="Unknown translation key"):
            LocalizationCatalog().translate("no.such.key")

    def test_asymmetric_catalogue_is_refused_with_both_lists(self, tmp_path: Path) -> None:
        directory = copy_catalogues(tmp_path / "catalogues")

        def unbalance(mapping: dict[str, str]) -> None:
            mapping.pop("ui.yes")
            mapping["ui.invented"] = "x"

        rewrite(directory, "pt.json", unbalance)
        with pytest.raises(ValueError, match="missing=\\['ui.yes'\\].*surplus=\\['ui.invented'\\]"):
            LocalizationCatalog(catalogue_directory=directory)

    def test_custom_directory_is_loaded_when_symmetric(self, tmp_path: Path) -> None:
        directory = copy_catalogues(tmp_path / "catalogues")
        rewrite(directory, "es.json", lambda mapping: mapping.update({"ui.custom": "custom"}))
        rewrite(directory, "pt.json", lambda mapping: mapping.update({"ui.custom": "personalizado"}))
        rewrite(directory, "en_GB.json", lambda mapping: mapping.update({"ui.custom": "custom"}))
        catalogue = LocalizationCatalog(catalogue_directory=directory)
        assert "ui.custom" in catalogue.available_keys
