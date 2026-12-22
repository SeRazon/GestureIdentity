"""桌面端设计令牌：颜色 / 字体 / 全局 QSS。

设计取向：中性底色 + 单一克制的墨蓝强调色；数值用近黑字重而非彩色；
状态用"圆点 + 文字"表达，少用胶囊；技术参数不进入用户文案。
"""
import tempfile
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QLabel, QWidget

# ---- 颜色 ----
BG = "#F6F7F9"
SIDEBAR = "#FCFCFD"
CARD = "#FFFFFF"
BORDER = "#E8EAEF"
BORDER_SOFT = "#F2F4F7"
TEXT = "#1B2433"
TEXT2 = "#5A6472"
TEXT3 = "#6B7280"
ACCENT = "#2B63D9"
ACCENT_HOVER = "#2456C0"
ACCENT_PRESSED = "#1E4AA6"
ACCENT_SOFT = "#EDF2FC"
SUCCESS = "#1D9A6C"
SUCCESS_SOFT = "#E9F6F0"
WARN = "#C1781B"
WARN_SOFT = "#FCF3E6"
DANGER = "#C8443C"
DANGER_SOFT = "#FBEDEC"
VIDEO_BG = "#11151B"
GRID = "#EFF1F5"

FONT_FAMILY = "Segoe UI Variable Text"
FONT_FALLBACK = "Microsoft YaHei UI"

def app_font() -> QFont:
    f = QFont(FONT_FAMILY, 10)
    f.setFamilies([FONT_FAMILY, "Segoe UI", FONT_FALLBACK, "PingFang SC"])
    f.setHintingPreference(QFont.PreferFullHinting)
    return f

def check_icon_path() -> str:
    """对勾图标路径（文件由 ensure_check_icon 在 QApplication 就绪后生成）。"""
    p = Path(tempfile.gettempdir()) / "gestureidentity" / "check.png"
    return str(p).replace("\\", "/")

CHECK_ICON = check_icon_path()
_CHECK_READY = False

def ensure_check_icon():
    """必须在 QApplication 创建之后调用：QPixmap 不能早于 QGuiApplication。"""
    global _CHECK_READY
    if _CHECK_READY:
        return
    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:
        return
    p = Path(CHECK_ICON)
    p.parent.mkdir(parents=True, exist_ok=True)
    pm = QPixmap(18, 18)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor("#FFFFFF"))
    pen.setWidthF(2.4)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    path = QPainterPath(QPointF(4, 9.2))
    path.lineTo(7.4, 13.0)
    path.lineTo(14, 4.8)
    painter.drawPath(path)
    painter.end()
    pm.save(str(p))
    _CHECK_READY = True

APP_QSS = f"""
QWidget {{
    color: {TEXT};
    font-family: "{FONT_FAMILY}", "Segoe UI", "{FONT_FALLBACK}";
    font-size: 13px;
}}
QMainWindow, #Root {{ background: {BG}; }}

#Sidebar {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
#BrandName {{ font-size: 15px; font-weight: 600; color: {TEXT}; }}
#BrandSub {{ font-size: 11px; color: {TEXT3}; }}
#PageTitle {{ font-size: 22px; font-weight: 600; color: {TEXT}; }}
#PageSubtitle {{ font-size: 12px; color: {TEXT3}; }}

QPushButton {{ cursor: pointer; }}
QPushButton[class="nav"] {{
    text-align: left; padding: 0 12px; min-height: 38px;
    border: none; border-radius: 8px; background: transparent;
    color: {TEXT2}; font-size: 13px;
}}
QPushButton[class="nav"]:hover {{ background: #F1F3F7; color: {TEXT}; }}
QPushButton[class="nav"]:checked {{ background: {ACCENT_SOFT}; color: {ACCENT_HOVER}; font-weight: 600; }}

QPushButton[class="primary"] {{
    background: {ACCENT}; color: #FFFFFF; border: none; border-radius: 8px;
    min-height: 36px; padding: 0 16px; font-weight: 600;
}}
QPushButton[class="primary"]:hover {{ background: {ACCENT_HOVER}; }}
QPushButton[class="primary"]:pressed {{ background: {ACCENT_PRESSED}; }}
QPushButton[class="primary"]:disabled {{ background: #C8D6EF; color: #F4F7FC; }}

QPushButton[class="secondary"] {{
    background: #FFFFFF; border: 1px solid #DCE1E8; border-radius: 8px;
    min-height: 36px; padding: 0 14px; color: {TEXT};
}}
QPushButton[class="secondary"]:hover {{ border-color: #C3CAD6; background: #FAFBFC; }}
QPushButton[class="secondary"]:disabled {{ color: {TEXT3}; border-color: {BORDER}; background: #FBFBFC; }}

QPushButton[class="dangerSoft"] {{
    background: #FFFFFF; color: #B23B34; border: 1px solid #E7C6C3; border-radius: 8px;
    min-height: 36px; padding: 0 16px; font-weight: 600;
}}
QPushButton[class="dangerSoft"]:hover {{ background: {DANGER_SOFT}; border-color: #DDB2AE; }}

QPushButton[class="link"] {{
    background: transparent; border: none; color: {ACCENT_HOVER};
    padding: 2px 6px; font-size: 12.5px; border-radius: 6px;
}}
QPushButton[class="link"]:hover {{ background: {ACCENT_SOFT}; }}
QPushButton[class="quiet"] {{
    background: transparent; border: none; color: {TEXT2};
    padding: 2px 6px; font-size: 12.5px; border-radius: 6px;
}}
QPushButton[class="quiet"]:hover {{ background: #F1F3F7; color: {TEXT}; }}

QPushButton[class="seg"] {{
    border: none; background: transparent; border-radius: 6px;
    min-height: 30px; padding: 0 10px; color: {TEXT2}; font-size: 12.5px;
}}
QPushButton[class="seg"]:hover {{ color: {TEXT}; }}
QPushButton[class="seg"]:checked {{
    background: #FFFFFF; border: 1px solid #E4E7ED;
    color: {TEXT}; font-weight: 600;
}}

QFrame[class="segWrap"] {{ background: #EFF1F5; border-radius: 9px; }}
QFrame[class="card"] {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame[class="divider"] {{ background: {BORDER_SOFT}; max-height: 1px; min-height: 1px; border: none; }}

QLabel[class="section"] {{ font-size: 13px; font-weight: 600; color: #2A3342; }}
QLabel[class="muted"] {{ color: {TEXT3}; font-size: 12.5px; }}
QLabel[class="kpiValue"] {{ font-size: 26px; font-weight: 600; color: {TEXT}; }}
QLabel[class="kpiLabel"] {{ font-size: 12px; color: {TEXT3}; }}

QLabel[class="chip"] {{
    border-radius: 10px; font-size: 11px; font-weight: 600;
    background: #F3F5F9; color: {TEXT2}; border: none;
}}
QLabel[class="chip"][variant="ok"] {{ background: {SUCCESS_SOFT}; color: #167A55; }}
QLabel[class="chip"][variant="warn"] {{ background: {WARN_SOFT}; color: #A6650F; }}
QLabel[class="chip"][variant="danger"] {{ background: {DANGER_SOFT}; color: #B23B34; }}
QLabel[class="chip"][variant="info"] {{ background: {ACCENT_SOFT}; color: {ACCENT_HOVER}; }}

QTableWidget {{
    background: transparent; border: none; font-size: 12.5px;
    selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT};
}}
QHeaderView {{ background: transparent; border: none; }}
QHeaderView::section {{
    background: transparent; border: none; border-bottom: 1px solid {BORDER};
    color: {TEXT3}; font-size: 11.5px; font-weight: 500; padding: 7px 8px; text-align: left;
}}
QTableWidget::item {{ border-bottom: 1px solid {BORDER_SOFT}; padding: 6px 8px; color: #3C4657; }}
QTableWidget::item:selected {{ background: {ACCENT_SOFT}; color: {TEXT}; }}
QTableCornerButton::section {{ background: transparent; border: none; }}

QProgressBar[class="score"] {{
    background: #EDEFF3; border: none; border-radius: 3px;
}}
QProgressBar[class="score"]::chunk {{
    background: {ACCENT}; border-radius: 3px;
}}

QCheckBox {{ spacing: 8px; color: {TEXT2}; font-size: 13px; }}
QCheckBox::indicator {{
    width: 18px; height: 18px; border: 1px solid #D9DEE8;
    border-radius: 5px; background: #FFFFFF;
}}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked {{
    background: {ACCENT}; border-color: {ACCENT}; image: url("{CHECK_ICON}");
}}

QComboBox, QSpinBox {{
    background: #FFFFFF; border: 1px solid #DCE1E8; border-radius: 8px;
    min-height: 32px; padding: 0 10px; color: {TEXT};
}}
QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; background: #F5F7FA; border: none; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {ACCENT_SOFT}; }}
QComboBox:hover {{ border-color: #C3CAD6; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: #FFFFFF; border: 1px solid {BORDER}; outline: none;
    selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT};
}}

QSlider::groove:horizontal {{ height: 4px; background: #E4E7ED; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    width: 12px; height: 12px; margin: -5px 0; border-radius: 7px;
    background: #FFFFFF; border: 2px solid {ACCENT};
}}
QSlider::handle:horizontal:hover {{ border-color: {ACCENT_HOVER}; }}

QScrollArea {{ border: none; background: transparent; }}
#ScrollHost {{ background: {BG}; }}
QScrollBar:vertical {{ width: 10px; background: transparent; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #DDE1E8; border-radius: 4px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: #C9CFD9; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

QPushButton:focus, QComboBox:focus, QCheckBox:focus, QSlider:focus {{
    outline: none; border: 2px solid {ACCENT};
}}
QPushButton[class="nav"]:focus {{ background: {ACCENT_SOFT}; color: {ACCENT_HOVER}; }}
QTableWidget:focus {{ border: 1px solid {ACCENT}; }}
QLineEdit:focus, QSpinBox:focus {{ border: 2px solid {ACCENT}; }}

QDialog {{ background: {CARD}; }}
QToolTip {{
    background: #232B38; color: #FFFFFF; border: none;
    padding: 5px 8px; border-radius: 6px; font-size: 12px;
}}
"""

def apply_shadow(widget: QWidget, blur: int = 24, dy: int = 3, alpha: int = 14):
    """给卡片加一层非常克制的投影，避免扁平感。"""
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, dy)
    eff.setColor(QColor(17, 24, 39, alpha))
    widget.setGraphicsEffect(eff)
    return eff

def chip(text: str, variant: str = "neutral") -> QLabel:
    lb = QLabel(text)
    lb.setProperty("class", "chip")
    lb.setProperty("variant", variant)
    # 用 contentsMargins 撑开胶囊：QSS padding 不计入 sizeHint，会被表格等布局裁切
    lb.setContentsMargins(9, 2, 9, 2)
    return lb
