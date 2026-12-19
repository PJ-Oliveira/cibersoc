from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from cibersoc.application import PRODUCTIVE_ASSOCIATION_ID, FederationWorkspace, run_demonstration
from cibersoc.charter import PRINCIPLES
from cibersoc.federation import Resolution
from cibersoc.i18n.translator import LocalizationCatalog, SupportedLocale
from cibersoc.ui.window import FederationWindow, launch_application


def window_for(qtbot: QtBot, workspace: FederationWorkspace | None = None, locale: SupportedLocale = SupportedLocale.ENGLISH_UK) -> FederationWindow:
    catalog = LocalizationCatalog(initial_locale=locale)
    window = FederationWindow(catalog, workspace if workspace is not None else run_demonstration())
    qtbot.addWidget(window)
    return window


def tab_text(window: FederationWindow, index: int) -> str:
    return window._tabs.tabText(index)


def row_count(window: FederationWindow, table_name: str) -> int:
    return getattr(window, table_name).rowCount()


def cell(window: FederationWindow, table_name: str, row: int, column: int) -> str:
    return getattr(window, table_name).item(row, column).text()


class TestFederationWindow:
    def test_shows_six_tabs_titled_in_the_active_locale(self, qtbot: QtBot) -> None:
        window = window_for(qtbot)
        assert window._tabs.count() == 6
        assert tab_text(window, 0) == "Federation"

    def test_federation_table_lists_every_autonomous_unit(self, qtbot: QtBot) -> None:
        window = window_for(qtbot)
        assert row_count(window, "_federation_table") == len(window._workspace.network.units)
        assert cell(window, "_federation_table", 0, 0) == window._workspace.network.units[0].unit_id

    def test_agreement_table_shows_each_unit_resolution(self, qtbot: QtBot) -> None:
        window = window_for(qtbot)
        assert row_count(window, "_agreement_table") == len(window._workspace.agreement_results)
        states = {cell(window, "_agreement_table", row, 1) for row in range(row_count(window, "_agreement_table"))}
        assert "ADOPTED_WITH_EXEMPTIONS" in states
        assert window._agreement_note.text() == ""

    def test_agreement_without_resolution_is_shown_as_none(self, qtbot: QtBot) -> None:
        workspace = run_demonstration()
        workspace.agreement_results = {"COM-CURITIBA-MATRIZ": None}
        window = window_for(qtbot, workspace)
        assert row_count(window, "_agreement_table") == 1
        assert cell(window, "_agreement_table", 0, 1) == window._translate("ui.none")
        assert cell(window, "_agreement_table", 0, 2) == "0"

    def test_mandate_table_lists_delegates_and_cycles(self, qtbot: QtBot) -> None:
        window = window_for(qtbot)
        assert row_count(window, "_mandate_table") == len(window._workspace.delegation.mandates)
        assert "–" in cell(window, "_mandate_table", 0, 3)

    def test_association_tab_reports_the_surplus_and_the_consequence(self, qtbot: QtBot) -> None:
        window = window_for(qtbot)
        text = window._association_view.toPlainText()
        assert "ASSOC-METAL-PR" in text
        assert "PLANO-BASE" in text

    def test_empty_workspace_says_what_is_missing(self, qtbot: QtBot) -> None:
        window = window_for(qtbot, FederationWorkspace.bootstrap())
        assert window._agreement_note.text() == window._translate("ui.no_agreement")
        assert window._mandate_note.text() == window._translate("ui.no_mandates")
        text = window._association_view.toPlainText()
        assert window._translate("ui.no_receipt") in text
        assert window._translate("ui.no_consequence") in text

    def test_awards_and_commitments_are_listed_in_the_justice_tab(self, qtbot: QtBot) -> None:
        window = window_for(qtbot)
        assert row_count(window, "_awards_table") == 1
        assert cell(window, "_awards_table", 0, 0) == "CASO-001"
        assert row_count(window, "_commitments_table") == 2

    def test_charter_tab_lists_all_refused_principles_and_the_log(self, qtbot: QtBot) -> None:
        window = window_for(qtbot)
        assert row_count(window, "_principles_table") == len(PRINCIPLES)
        assert cell(window, "_principles_table", 0, 0) == "P01"
        assert window._log_view.toPlainText().count("\n") > 0

    def test_switching_language_retranslates_the_whole_window(self, qtbot: QtBot) -> None:
        window = window_for(qtbot)
        window._language.setCurrentIndex(window._language.findText("pt"))
        assert window._catalog.active_locale is SupportedLocale.PORTUGUESE
        assert window.windowTitle() == window._translate("ui.window_title")
        assert tab_text(window, 0) != "Federation"

    def test_run_button_recomputes_the_demonstration(self, qtbot: QtBot) -> None:
        window = window_for(qtbot, FederationWorkspace.bootstrap())
        assert window._association_view.toPlainText().count("\n") >= 0
        before = window._workspace
        window._run.click()
        assert window._workspace is not before
        assert row_count(window, "_awards_table") == 1

    def test_table_headers_follow_the_locale(self, qtbot: QtBot) -> None:
        window = window_for(qtbot, locale=SupportedLocale.SPANISH)
        header_item = window._federation_table.horizontalHeaderItem(0)
        assert header_item is not None
        assert header_item.text() == window._translate("ui.col_unit")


class TestLaunch:
    def test_launch_shows_the_window_and_returns_when_the_loop_quits(self, qtbot: QtBot) -> None:
        application = QApplication.instance()
        assert isinstance(application, QApplication)
        QTimer.singleShot(0, application.quit)
        assert launch_application([]) == 0
