from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from cibersoc.ui.icon import (
    apply_macos_dock_icon,
    build_freedom_wings_icon,
    build_freedom_wings_pixmap,
    export_emblem_assets,
    export_fullhd_wallpaper,
    export_hd_emblem_image,
    generate_freedom_wings_svg,
    render_freedom_wings_fullhd_image,
    render_freedom_wings_image,
    resolve_fullhd_locale,
)
from cibersoc.ui.theme import (
    DEFAULT_PALETTE,
    MAX_FONT_POINTS,
    MIN_FONT_POINTS,
    DarkCappuccinoPalette,
    build_dark_cappuccino_stylesheet,
    clamp_font_points,
    font_scale_factor,
    quote_font_family_list,
)
from cibersoc.ui.widgets import (
    ResponsiveGroupBox,
    ResponsiveLayoutMode,
    ResponsivePushButton,
    build_reading_font,
    compute_adaptive_window_size,
    register_bundled_fonts,
)

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class TestIcon:
    def test_emblem_is_rendered_at_the_requested_size(self, qapp: QApplication) -> None:
        image = render_freedom_wings_image(64)
        assert (image.width(), image.height()) == (64, 64)
        assert image.pixelColor(32, 32).alpha() > 0

    def test_default_emblem_size(self, qapp: QApplication) -> None:
        assert render_freedom_wings_image().width() == 512

    def test_pixmap_and_icon_carry_every_standard_size(self, qapp: QApplication) -> None:
        pixmap = build_freedom_wings_pixmap(48)
        assert (pixmap.width(), pixmap.height()) == (48, 48)
        icon = build_freedom_wings_icon()
        assert len(icon.availableSizes()) == 8

    def test_svg_is_well_formed_and_declares_its_size(self) -> None:
        root = ElementTree.fromstring(generate_freedom_wings_svg())
        assert root.tag.endswith("svg")
        assert root.attrib["width"] == "512"
        assert root.attrib["viewBox"] == "0 0 512 512"

    def test_locale_resolution_accepts_the_three_locales(self) -> None:
        assert resolve_fullhd_locale("pt") == "pt"
        assert resolve_fullhd_locale("en-GB") == "en-GB"
        assert resolve_fullhd_locale("es") == "es"

    def test_locale_resolution_matches_loose_tags_and_falls_back_to_portuguese(self) -> None:
        assert resolve_fullhd_locale("EN-us") == "en-GB"
        assert resolve_fullhd_locale("es-AR") == "es"
        assert resolve_fullhd_locale("fr") == "pt"
        assert resolve_fullhd_locale(None) == "pt"

    def test_fullhd_wallpaper_has_the_requested_geometry(self, qapp: QApplication) -> None:
        image = render_freedom_wings_fullhd_image(320, 180, locale="en-GB")
        assert (image.width(), image.height()) == (320, 180)

    def test_fullhd_wallpaper_is_written_per_locale(self, tmp_path: Path, qapp: QApplication) -> None:
        written = export_fullhd_wallpaper(tmp_path, locale="es")
        assert written.name == "cibersoc_freedom_wings_fullhd_es.png"
        assert written.read_bytes().startswith(PNG_SIGNATURE)

    def test_hd_emblem_is_exported(self, tmp_path: Path, qapp: QApplication) -> None:
        target = export_hd_emblem_image(tmp_path)
        assert target == tmp_path / "cibersoc_emblem_hd.png"
        assert target.read_bytes().startswith(PNG_SIGNATURE)

    def test_emblem_assets_are_exported_together(self, tmp_path: Path, qapp: QApplication) -> None:
        png_path, svg_path = export_emblem_assets(tmp_path / "icons")
        assert png_path == tmp_path / "icons" / "cibersoc_emblem.png"
        assert svg_path.read_text(encoding="utf-8").startswith("<svg")
        names = {path.name for path in (tmp_path / "images").iterdir()}
        assert names == {
            "cibersoc_emblem_hd.png",
            "cibersoc_freedom_wings_fullhd_pt.png",
            "cibersoc_freedom_wings_fullhd_en_GB.png",
            "cibersoc_freedom_wings_fullhd_es.png",
        }

    def test_dock_icon_is_a_no_op_outside_macos(self, qapp: QApplication) -> None:
        assert apply_macos_dock_icon(platform_name="linux") is False


class TestTheme:
    def test_font_points_are_clamped_to_the_supported_range(self) -> None:
        assert clamp_font_points(0) == MIN_FONT_POINTS
        assert clamp_font_points(999) == MAX_FONT_POINTS
        assert clamp_font_points(14.6) == 15

    def test_scale_factor_is_relative_to_the_reference_size(self) -> None:
        assert font_scale_factor(13) == 1.0
        assert font_scale_factor(26) == 2.0

    def test_font_families_are_quoted_only_when_they_contain_spaces(self) -> None:
        assert quote_font_family_list(("DejaVu Sans", "serif")) == '"DejaVu Sans", serif'

    def test_stylesheet_scales_with_the_base_font(self) -> None:
        small = build_dark_cappuccino_stylesheet(DEFAULT_PALETTE, 12)
        large = build_dark_cappuccino_stylesheet(DEFAULT_PALETTE, 30)
        assert "QMainWindow" in small
        assert small != large

    def test_custom_palette_colours_reach_the_stylesheet(self) -> None:
        palette = DarkCappuccinoPalette(accent_crema_amber="#123456")
        assert "#123456" in build_dark_cappuccino_stylesheet(palette)


class TestWidgets:
    def test_window_size_adapts_to_the_available_screen(self) -> None:
        assert compute_adaptive_window_size(2000, 1200) == (1320, 880)
        assert compute_adaptive_window_size(500, 300) == (500, 300)
        assert compute_adaptive_window_size(1000, 700) == (880, 616)

    def test_bundled_fonts_register_and_invalid_files_are_skipped(self, tmp_path: Path) -> None:
        assert len(register_bundled_fonts()) == 2
        (tmp_path / "broken.ttf").write_bytes(b"not a font")
        assert register_bundled_fonts(tmp_path) == ()

    def test_reading_font_uses_the_clamped_size(self) -> None:
        font = build_reading_font(999)
        assert isinstance(font, QFont)
        assert font.pointSizeF() == MAX_FONT_POINTS

    def test_layout_modes_are_named(self) -> None:
        assert ResponsiveLayoutMode.COMPACT.value == "COMPACT"
        assert ResponsiveLayoutMode.EXPANDED.value == "EXPANDED"

    def test_push_button_escapes_ampersands_in_its_title(self, qapp: QApplication) -> None:
        button = ResponsivePushButton()
        button.setText("Salvar && sair")
        assert button.text() == "Salvar && sair"
        assert button.toolTip() == "Salvar && sair"

    def test_push_button_elides_text_that_does_not_fit(self, qapp: QApplication) -> None:
        button = ResponsivePushButton()
        button.setText("Texto extremamente longo que não cabe no botão")
        button.show()
        button.resize(80, 30)
        assert button.text().endswith("…")
        assert button.minimumSizeHint().width() <= button.sizeHint().width()

    def test_push_button_keeps_full_text_when_it_fits(self, qapp: QApplication) -> None:
        button = ResponsivePushButton()
        button.resize(600, 40)
        button.setText("Curto")
        button.setText("Curto")
        assert button.text() == "Curto"

    def test_group_box_escapes_ampersands_in_its_title(self, qapp: QApplication) -> None:
        box = ResponsiveGroupBox()
        box.setTitle("Federação & Comunas")
        assert box.title() == "Federação & Comunas"
        assert box.minimumSizeHint().width() <= 260
