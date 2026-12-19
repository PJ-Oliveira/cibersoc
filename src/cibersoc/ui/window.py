from __future__ import annotations

import sys
from collections.abc import Sequence

from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..application import FederationWorkspace, run_demonstration
from ..charter import PRINCIPLES
from ..federation import AutonomousUnit, UnitKind
from ..i18n.translator import LocalizationCatalog, SupportedLocale
from .icon import build_freedom_wings_icon
from .theme import DEFAULT_FONT_POINTS, DEFAULT_PALETTE, build_dark_cappuccino_stylesheet
from .widgets import compute_adaptive_window_size, register_bundled_fonts

KIND_KEYS: dict[UnitKind, str] = {
    UnitKind.COMMUNE: "ui.kind.commune",
    UnitKind.PRODUCTIVE_ASSOCIATION: "ui.kind.productive_association",
}


class FederationWindow(QMainWindow):
    def __init__(self, catalog: LocalizationCatalog, workspace: FederationWorkspace) -> None:
        super().__init__()
        self._catalog = catalog
        self._workspace = workspace
        self._header_keys: dict[QTableWidget, tuple[str, ...]] = {}
        self.setWindowIcon(build_freedom_wings_icon())

        self._title = QLabel()
        self._language_label = QLabel()
        self._language = QComboBox()
        for locale in SupportedLocale:
            self._language.addItem(locale.value)
        self._language.setCurrentIndex(self._language.findText(catalog.active_locale.value))
        self._language.currentIndexChanged.connect(self._on_language_changed)
        self._run = QPushButton()
        self._run.clicked.connect(self._on_run_clicked)

        header = QHBoxLayout()
        header.addWidget(self._title, 1)
        header.addWidget(self._language_label)
        header.addWidget(self._language)
        header.addWidget(self._run)

        self._tabs = QTabWidget()
        self._federation_table = self._table(("ui.col_unit", "ui.col_kind", "ui.col_members", "ui.col_federations"))
        self._agreement_table = self._table(("ui.col_unit", "ui.col_resolution", "ui.col_exempt"))
        self._agreement_note = QLabel()
        self._mandate_table = self._table(("ui.col_delegate", "ui.col_assembly", "ui.col_status", "ui.col_cycles"))
        self._mandate_note = QLabel()
        self._justice_section = QLabel()
        self._association_view = QPlainTextEdit()
        self._association_view.setReadOnly(True)
        self._awards_table = self._table(("ui.col_case", "ui.col_panel", "ui.col_resolution"))
        self._commitments_table = self._table(("ui.col_helper", "ui.col_destination", "ui.col_count"))
        self._principles_table = self._table(("ui.col_principle", "ui.col_refused"))
        self._log_view = QPlainTextEdit()
        self._log_view.setReadOnly(True)

        agreement_page = self._page(self._agreement_note, self._agreement_table)
        mandate_page = self._page(self._mandate_note, self._mandate_table)
        justice_page = QWidget()
        justice_layout = QVBoxLayout(justice_page)
        justice_layout.addWidget(self._justice_section)
        justice_layout.addWidget(self._awards_table)
        justice_layout.addWidget(self._commitments_table)
        charter_page = QWidget()
        charter_layout = QVBoxLayout(charter_page)
        charter_layout.addWidget(self._principles_table)
        charter_layout.addWidget(self._log_view)

        self._tab_pages: tuple[tuple[str, QWidget], ...] = (
            ("ui.tab_federation", self._federation_table),
            ("ui.tab_agreements", agreement_page),
            ("ui.tab_mandates", mandate_page),
            ("ui.tab_association", self._association_view),
            ("ui.tab_justice", justice_page),
            ("ui.tab_charter_log", charter_page),
        )
        for _, page in self._tab_pages:
            self._tabs.addTab(page, "")

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.addLayout(header)
        layout.addWidget(self._tabs)
        self.setCentralWidget(container)

        self._retranslate()
        self._refresh()

    def _table(self, header_keys: tuple[str, ...]) -> QTableWidget:
        table = QTableWidget(0, len(header_keys))
        self._header_keys[table] = header_keys
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        return table

    def _page(self, note: QLabel, table: QTableWidget) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(note)
        layout.addWidget(table)
        return page

    def _translate(self, key: str, **parameters: object) -> str:
        return self._catalog.translate(key, **parameters)

    def _on_language_changed(self, index: int) -> None:
        self._catalog.switch_locale(SupportedLocale(self._language.itemText(index)))
        self._retranslate()
        self._refresh()

    def _on_run_clicked(self) -> None:
        self._workspace = run_demonstration()
        self._refresh()

    def _retranslate(self) -> None:
        self.setWindowTitle(self._translate("ui.window_title"))
        self._title.setText(self._translate("ui.window_title"))
        self._language_label.setText(self._translate("ui.language_label"))
        self._run.setText(self._translate("ui.run_demonstration"))
        for index, (key, _) in enumerate(self._tab_pages):
            self._tabs.setTabText(index, self._translate(key))
        for table, keys in self._header_keys.items():
            table.setHorizontalHeaderLabels([self._translate(key) for key in keys])
        self._justice_section.setText(self._translate("ui.section_awards"))

    def _refresh(self) -> None:
        self._fill_federation()
        self._fill_agreements()
        self._fill_mandates()
        self._association_view.setPlainText(self._association_text())
        self._fill_awards()
        self._fill_commitments()
        self._fill_principles()
        self._log_view.setPlainText(
            "\n".join(entry.render(self._catalog) for entry in self._workspace.log)
        )

    def _fill_federation(self) -> None:
        units: Sequence[AutonomousUnit] = self._workspace.network.units
        federations = self._workspace.network.federations
        rows: list[tuple[str, ...]] = []
        for unit in units:
            adhered = ", ".join(
                federation.federation_id
                for federation in federations
                if unit.unit_id in federation.adherent_ids
            )
            rows.append(
                (
                    unit.unit_id,
                    self._translate(KIND_KEYS[unit.kind]),
                    str(len(unit.member_ids)),
                    adhered or self._translate("ui.none"),
                )
            )
        self._set_rows(self._federation_table, rows)

    def _fill_agreements(self) -> None:
        results = self._workspace.agreement_results
        self._agreement_note.setText("" if results else self._translate("ui.no_agreement"))
        rows = [
            (
                unit_id,
                resolution.state.value if resolution is not None else self._translate("ui.none"),
                str(len(resolution.exempt_member_ids)) if resolution is not None else "0",
            )
            for unit_id, resolution in results.items()
        ]
        self._set_rows(self._agreement_table, rows)

    def _fill_mandates(self) -> None:
        mandates = self._workspace.delegation.mandates
        self._mandate_note.setText("" if mandates else self._translate("ui.no_mandates"))
        rows = [
            (
                mandate.delegate_id,
                mandate.assembly_id,
                mandate.status.value,
                f"{mandate.start_cycle}–{mandate.end_cycle}",
            )
            for mandate in mandates
        ]
        self._set_rows(self._mandate_table, rows)

    def _association_text(self) -> str:
        lines: list[str] = []
        receipt = self._workspace.last_receipt
        if receipt is None:
            lines.append(self._translate("ui.no_receipt"))
        else:
            lines.append(
                self._translate(
                    "ui.association_summary",
                    association=receipt.association_id,
                    net=f"{receipt.distributable_net_profit:.2f}",
                    share=f"{receipt.equal_full_share_per_member:.2f}",
                    retained=f"{receipt.corporate_retained_profit:.2f}",
                    carry=f"{receipt.next_carry_over_cents:.2f}",
                    members=receipt.eligible_member_count,
                )
            )
        lines.append("")
        report = self._workspace.last_consequence
        if report is None:
            lines.append(self._translate("ui.no_consequence"))
        else:
            lines.append(
                self._translate(
                    "ui.consequence_summary",
                    scenario=report.scenario_id,
                    draw=f"{report.carbon_draw_megatons:.1f}",
                    budget=f"{report.carbon_budget_megatons:.1f}",
                    within=self._translate("ui.yes" if report.within_carbon_budget else "ui.no"),
                    violations=", ".join(report.capacity_violations) or self._translate("ui.none"),
                )
            )
        return "\n".join(lines)

    def _fill_awards(self) -> None:
        rows = [
            (award.case_id, ", ".join(award.panel_ids), award.award_text)
            for award in self._workspace.awards
        ]
        self._set_rows(self._awards_table, rows)

    def _fill_commitments(self) -> None:
        rows = [
            (
                commitment.helper_unit_id,
                commitment.destination_unit_id,
                str(len(commitment.defender_ids)),
            )
            for commitment in self._workspace.commitments
        ]
        self._set_rows(self._commitments_table, rows)

    def _fill_principles(self) -> None:
        rows = [
            (
                principle.principle_id,
                self._translate(f"charter.refused.{principle.refused_failure}"),
            )
            for principle in PRINCIPLES
        ]
        self._set_rows(self._principles_table, rows)

    def _set_rows(self, table: QTableWidget, rows: Sequence[tuple[str, ...]]) -> None:
        table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                table.setItem(row_index, column_index, QTableWidgetItem(value))


def launch_application(argv: Sequence[str] | None = None) -> int:
    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(list(argv or sys.argv))
    register_bundled_fonts()
    app.setStyleSheet(build_dark_cappuccino_stylesheet(DEFAULT_PALETTE, DEFAULT_FONT_POINTS))
    catalog = LocalizationCatalog(SupportedLocale.ENGLISH_UK)
    window = FederationWindow(catalog, run_demonstration())
    available = app.primaryScreen().availableGeometry()
    width, height = compute_adaptive_window_size(available.width(), available.height())
    window.resize(width, height)
    window.show()
    return app.exec()
