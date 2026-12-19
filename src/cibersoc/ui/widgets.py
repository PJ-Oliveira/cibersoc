from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFont, QFontDatabase, QResizeEvent
from PySide6.QtWidgets import QGroupBox, QPushButton, QSizePolicy, QWidget

from .theme import READABLE_FONT_FAMILIES, clamp_font_points

BUNDLED_FONT_DIRECTORY: Path = Path(__file__).resolve().parent / "assets" / "fonts"


class ResponsiveLayoutMode(StrEnum):
    COMPACT = "COMPACT"
    EXPANDED = "EXPANDED"


def compute_adaptive_window_size(available_width: int, available_height: int) -> tuple[int, int]:
    clamped_width = max(640, min(1320, int(available_width * 0.88)))
    clamped_height = max(480, min(880, int(available_height * 0.88)))
    return min(clamped_width, max(640, available_width)), min(
        clamped_height, max(480, available_height)
    )


def register_bundled_fonts(directory: Path | None = None) -> tuple[int, ...]:
    target_directory = directory if directory is not None else BUNDLED_FONT_DIRECTORY
    registered_identifiers: list[int] = []
    for font_file in sorted(target_directory.glob("*.ttf")):
        identifier = QFontDatabase.addApplicationFont(str(font_file))
        if identifier >= 0:
            registered_identifiers.append(identifier)
    return tuple(registered_identifiers)


def build_reading_font(points: int) -> QFont:
    font = QFont()
    font.setFamilies(list(READABLE_FONT_FAMILIES))
    font.setPointSizeF(float(clamp_font_points(points)))
    return font


class ResponsivePushButton(QPushButton):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._full_text = ""

    def text(self) -> str:
        return super().text().replace("&&", "&")

    def setText(self, text: str) -> None:
        self._full_text = text
        self.setToolTip(text)
        self._apply_elision()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._apply_elision()

    def _apply_elision(self) -> None:
        metrics = self.fontMetrics()
        available_width = max(24, self.width() - 2 * metrics.height())
        elided_text = metrics.elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, available_width
        )
        if elided_text != self.text():
            QPushButton.setText(self, elided_text.replace("&", "&&"))

    def minimumSizeHint(self) -> QSize:
        natural_hint = super().minimumSizeHint()
        return QSize(
            min(self.fontMetrics().horizontalAdvance("M") * 10, natural_hint.width()),
            natural_hint.height(),
        )


class ResponsiveGroupBox(QGroupBox):
    def setTitle(self, title: str) -> None:
        super().setTitle(title.replace("&", "&&"))

    def title(self) -> str:
        return super().title().replace("&&", "&")

    def minimumSizeHint(self) -> QSize:
        natural_hint = super().minimumSizeHint()
        return QSize(min(260, natural_hint.width()), natural_hint.height())
