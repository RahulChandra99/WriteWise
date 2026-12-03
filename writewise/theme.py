"""Themes, Ubuntu font loading, Qt stylesheet and the app icon."""
import os
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QIcon, QPainter, QPainterPath, QPen, QPixmap

THEMES = {
    "midnight": dict(name="Midnight", dark=True, bg="#16171b", surface="#1e2026", raised="#25272e",
                     border="#2c2f37", text="#e9e9ec", muted="#8d919b", accent="#8b7cf6", on_accent="#ffffff",
                     add="#1f3b30", add_text="#9be3bf", warn="#e9b949", warn_bg="#3d341c", bad="#ef6b73",
                     good="#4fc28f"),
    "snow": dict(name="Snow", dark=False, bg="#ffffff", surface="#f7f7f5", raised="#efefed",
                 border="#e3e3e0", text="#1d1d1f", muted="#8a8a8e", accent="#1d1d1f", on_accent="#ffffff",
                 add="#e3f4ea", add_text="#1b6b43", warn="#b7791f", warn_bg="#fbf0d9", bad="#c9363e",
                 good="#21865a"),
    "nord": dict(name="Nord", dark=True, bg="#2e3440", surface="#333a47", raised="#3b4252",
                 border="#434c5e", text="#eceff4", muted="#8f9bb3", accent="#88c0d0", on_accent="#2e3440",
                 add="#3a4d45", add_text="#a3be8c", warn="#ebcb8b", warn_bg="#4a4536", bad="#bf616a",
                 good="#a3be8c"),
    "sepia": dict(name="Sepia", dark=False, bg="#f7f3ec", surface="#f1ebe1", raised="#e9e1d4",
                  border="#e0d6c7", text="#2f2a24", muted="#8f8374", accent="#b5762b", on_accent="#ffffff",
                  add="#e7efd9", add_text="#4d6b23", warn="#b5762b", warn_bg="#f5e6cc", bad="#b5473d",
                  good="#4d7a3a"),
    "forest": dict(name="Forest", dark=True, bg="#0f1412", surface="#151c19", raised="#1b2420",
                   border="#24302b", text="#d7e4dc", muted="#7f948a", accent="#5fbf8f", on_accent="#0f1412",
                   add="#1d3a2c", add_text="#8fe0b5", warn="#d9b45a", warn_bg="#353020", bad="#e07a6f",
                   good="#5fbf8f"),
}
THEME_ORDER = ["system", "midnight", "snow", "nord", "sepia", "forest"]
TYPE_COLORS = {"spelling": "#e5656b", "grammar": "#8b7cf6", "punctuation": "#d9a43a",
               "word choice": "#4f9fe8", "clarity": "#3fb27f", "tone": "#e27fb0",
               "style": "#3fb5b8", "capitalization": "#e8914a"}


def asset_dir():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(base, "writewise", "assets")
    return p if os.path.isdir(p) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def load_fonts():
    fdir = os.path.join(asset_dir(), "fonts")
    for f in ("Ubuntu-Regular.ttf", "Ubuntu-Medium.ttf", "Ubuntu-Bold.ttf"):
        QFontDatabase.addApplicationFont(os.path.join(fdir, f))
    font = QFont("Ubuntu")
    font.setPointSizeF(10.5 if sys.platform.startswith("win") else 13)
    font.setHintingPreference(QFont.PreferNoHinting)
    return font


def resolve(theme_key: str) -> dict:
    if theme_key == "system" or theme_key not in THEMES:
        try:
            dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        except Exception:
            dark = True
        return THEMES["midnight" if dark else "snow"]
    return THEMES[theme_key]


def _chevron(color: str) -> str:
    """Write a small chevron SVG in the theme's colour (Qt stylesheets need an image file)."""
    import tempfile
    path = os.path.join(tempfile.gettempdir(), f"writewise_chevron_{color.strip('#')}.svg")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10">'
                    f'<path d="M1.5 3.5 L5 7 L8.5 3.5" fill="none" stroke="{color}" stroke-width="1.6" '
                    f'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    return path.replace("\\", "/")


def stylesheet(t: dict) -> str:
    return f"""
    * {{ font-family: 'Ubuntu'; color: {t['text']}; }}
    QWidget#Card, QWidget#Pill, QWidget#Toast, QWidget#Bubble {{
        background: {t['bg']}; border: 1px solid {t['border']}; border-radius: 14px; }}
    QWidget#Pill {{ border-radius: 18px; }}
    QWidget#Bubble {{ border-radius: 14px; background: {t['accent']}; border: none; }}
    QWidget#Window {{ background: {t['bg']}; }}
    QLabel {{ background: transparent; }}
    QLabel[role="muted"] {{ color: {t['muted']}; }}
    QLabel[role="title"] {{ font-size: 15pt; font-weight: 500; }}
    QLabel[role="h2"] {{ font-weight: 500; }}
    QLabel[role="good"] {{ color: {t['good']}; }}
    QLabel[role="warn"] {{ color: {t['warn']}; }}
    QLabel[role="bad"] {{ color: {t['bad']}; }}
    QLabel[role="stat"] {{ font-size: 20pt; font-weight: 500; }}
    QFrame[role="row"] {{ background: {t['surface']}; border-radius: 10px; }}
    QFrame[role="line"] {{ background: {t['border']}; max-height: 1px; min-height: 1px; border: none; }}
    QPushButton {{ background: transparent; border: none; border-radius: 13px; padding: 5px 12px; min-height: 18px; }}
    QPushButton:hover {{ background: {t['raised']}; }}
    QPushButton[kind="primary"] {{ background: {t['accent']}; color: {t['on_accent']}; border-radius: 8px;
        padding: 7px 14px; font-weight: 500; }}
    QPushButton[kind="primary"]:hover {{ background: {t['accent']}; }}
    QPushButton[kind="secondary"] {{ border: 1px solid {t['border']}; border-radius: 8px; padding: 6px 12px; }}
    QPushButton[kind="link"] {{ color: {t['muted']}; padding: 4px 6px; border-radius: 6px; }}
    QPushButton[kind="link"]:hover {{ color: {t['text']}; background: transparent; }}
    QPushButton[kind="pill-active"] {{ background: {t['accent']}; color: {t['on_accent']}; }}
    QPushButton[kind="swatch"] {{ border: 1px solid {t['border']}; border-radius: 10px; padding: 10px; text-align: left; }}
    QPushButton[kind="swatch"]:checked {{ border: 2px solid {t['accent']}; }}
    QPushButton[kind="tab"] {{ border: 1px solid {t['border']}; border-radius: 13px; padding: 5px 12px;
        color: {t['muted']}; }}
    QPushButton[kind="tab"]:checked {{ background: {t['accent']}; color: {t['on_accent']}; border-color: {t['accent']}; }}
    QTextEdit, QLineEdit, QComboBox {{ background: {t['surface']}; border: 1px solid {t['border']};
        border-radius: 10px; padding: 8px; selection-background-color: {t['accent']};
        selection-color: {t['on_accent']}; }}
    QTextEdit:focus, QLineEdit:focus {{ border: 1px solid {t['accent']}; }}
    QComboBox::drop-down {{ border: none; width: 26px; }}
    QComboBox::down-arrow {{ image: url('{_chevron(t['muted'])}'); width: 10px; height: 10px; }}
    QComboBox QAbstractItemView {{ background: {t['bg']}; border: 1px solid {t['border']};
        selection-background-color: {t['raised']}; selection-color: {t['text']}; outline: none; }}
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 5px; border: 1px solid {t['border']};
        background: {t['surface']}; }}
    QCheckBox::indicator:checked {{ background: {t['accent']}; border: 1px solid {t['accent']}; }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {t['raised']}; border-radius: 4px; min-height: 24px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QMenu {{ background: {t['bg']}; border: 1px solid {t['border']}; border-radius: 10px; padding: 6px; }}
    QMenu::item {{ padding: 6px 18px 6px 12px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {t['raised']}; }}
    QMenu::item:disabled {{ color: {t['muted']}; }}
    QMenu::separator {{ height: 1px; background: {t['border']}; margin: 4px 6px; }}
    QToolTip {{ background: {t['raised']}; color: {t['text']}; border: 1px solid {t['border']}; padding: 4px; }}
    """


def make_icon_pixmap(size=64, paused=False, accent="#6f5ff0") -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#7a7a85" if paused else accent))
    p.drawRoundedRect(QRectF(2, 2, size - 4, size - 4), size * 0.24, size * 0.24)
    s = size / 64
    pen = QPen(QColor("white"), max(2.0, 5 * s), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    path = QPainterPath(QPointF(15 * s, 20 * s))
    for x, y in ((23 * s, 44 * s), (32 * s, 26 * s), (41 * s, 44 * s), (49 * s, 20 * s)):
        path.lineTo(QPointF(x, y))
    p.drawPath(path)
    p.end()
    return pm


def app_icon(paused=False) -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(make_icon_pixmap(sz, paused))
    return icon
