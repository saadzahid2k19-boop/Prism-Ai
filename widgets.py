"""The building blocks of the window: icons, chat bubbles, animated dots and the floating bubble."""
import re

CODE_BLOCK = re.compile(r"```[^\n`]*\n(.*?)```", re.DOTALL)


def code_in(text):
    """The code inside ```fenced``` blocks, without the fence lines, ready to paste into an editor."""
    return "\n\n".join(block.rstrip() for block in CODE_BLOCK.findall(text))

from PySide6.QtCore import QByteArray, QPoint, QPointF, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

# Colours from the "Glass chat" design
TEAL = "#0f766e"
TEAL_BRIGHT = "#14b8a6"
TEAL_TEXT = "#5eead4"
RED = "#f87171"

ICONS = {
    "prism": '<path d="M10 4L2.5 19h15z"/><path d="M13.5 10.5L22 8M14.8 13L22 13M16 15.5L22 18"/>',
    "screen": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    "minus": '<path d="M5 12h14"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "send": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "stop": '<rect x="7" y="7" width="10" height="10" rx="1.5"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',
    "chevron": '<path d="M6 9l6 6 6-6"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    "save": '<path d="M6 3h12v18l-6-4-6 4z"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
}


def icon(name, color="#c5ccd3", size=18):
    """A crisp line icon drawn from a small SVG, in any colour."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)


class FlowLayout(QLayout):
    """Places widgets left to right and wraps to a new line when the row is full."""

    def __init__(self, parent=None, spacing=6):
        super().__init__(parent)
        self.items = []
        self.gap = spacing

    def addItem(self, item):
        self.items.append(item)

    def count(self):
        return len(self.items)

    def itemAt(self, index):
        return self.items[index] if 0 <= index < len(self.items) else None

    def takeAt(self, index):
        return self.items.pop(index) if 0 <= index < len(self.items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self.arrange(QRect(0, 0, width, 0), move=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self.arrange(rect, move=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self.items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def arrange(self, rect, move):
        x, y, line_height = rect.x(), rect.y(), 0
        for item in self.items:
            hint = item.sizeHint()
            if x + hint.width() > rect.right() + 1 and line_height:
                x, y, line_height = rect.x(), y + line_height + self.gap, 0
            if move:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self.gap
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y()


class Bubble(QFrame):
    """One chat message. Yours sit on the right in teal, answers on the left."""
    copy_clicked = Signal(str)
    simpler_clicked = Signal()
    save_clicked = Signal(object)

    def __init__(self, text, mine, note=""):
        super().__init__()
        self.mine = mine
        self.raw = text
        self.setObjectName("mine" if mine else "theirs")
        self.setMaximumWidth(300 if mine else 330)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Minimum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 10, 13, 10)
        layout.setSpacing(8)
        self.label = QLabel()
        self.label.setObjectName("bubbleText")
        self.label.setWordWrap(True)
        self.label.setTextFormat(Qt.MarkdownText)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        self.label.setOpenExternalLinks(True)
        layout.addWidget(self.label)
        self.note = QLabel(note, objectName="bubbleNote")
        self.note.setVisible(bool(note))
        layout.addWidget(self.note)
        self.actions = QWidget()
        row = QHBoxLayout(self.actions)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        copy = QPushButton(" Copy", objectName="mini")
        copy.setIcon(icon("copy", "#9aa4ad", 13))
        copy.clicked.connect(lambda: self.copy_clicked.emit(CODE_BLOCK.sub(lambda m: m.group(1), self.raw)))
        self.copy_code = QPushButton(" Copy code", objectName="mini")
        self.copy_code.setIcon(icon("copy", "#5eead4", 13))
        self.copy_code.setToolTip("Copy only the code, with its exact spacing, ready to paste into VS Code")
        self.copy_code.clicked.connect(lambda: self.copy_clicked.emit(code_in(self.raw)))
        self.copy_code.hide()
        simpler = QPushButton("Simpler", objectName="mini")
        simpler.clicked.connect(self.simpler_clicked.emit)
        self.save_button = QPushButton(" Save", objectName="mini")
        self.save_button.setIcon(icon("save", "#9aa4ad", 13))
        self.save_button.setToolTip("Save this explanation to your notes")
        self.save_button.clicked.connect(lambda: self.save_clicked.emit(self))
        self.question = ""
        for button in (self.copy_code, copy, simpler, self.save_button):
            button.setCursor(Qt.PointingHandCursor)
            row.addWidget(button)
        row.addStretch()
        self.actions.hide()
        layout.addWidget(self.actions)
        self.set_text(text)

    def set_text(self, text):
        self.raw = text
        self.label.setText(text)
        # Word-wrapped labels size themselves too narrow, so give long messages the full bubble width
        self.label.setMinimumWidth(self.maximumWidth() - 26 if len(text) > 38 else 0)

    def set_note(self, note):
        self.note.setText(note)
        self.note.setVisible(bool(note))

    def mark_saved(self):
        self.save_button.setText(" Saved")
        self.save_button.setEnabled(False)

    def finish(self, with_actions=True):
        self.actions.setVisible(with_actions and not self.mine and bool(self.raw.strip()))
        self.copy_code.setVisible(bool(code_in(self.raw)))


class TypingDots(QWidget):
    """Three dots that fade in turn while the model is thinking."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(64, 36)
        self.step = 0
        self.timer = QTimer(self, interval=140, timeout=self.tick)
        self.timer.start()

    def tick(self):
        self.step = (self.step + 1) % 9
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#252c33")))
        painter.setBrush(QColor("#1b2127"))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 14, 14)
        for i in range(3):
            colour = QColor(TEAL_TEXT)
            colour.setAlphaF(1.0 if (self.step // 3) == i else 0.3)
            painter.setPen(Qt.NoPen)
            painter.setBrush(colour)
            painter.drawEllipse(QPoint(18 + i * 14, 18), 4, 4)


class PulseDot(QWidget):
    """A red dot with a soft ring that grows and fades, like a 'live' light."""

    def __init__(self, size=16):
        super().__init__()
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.phase = 0.0
        self.timer = QTimer(self, interval=40, timeout=self.tick)
        self.timer.start()

    def tick(self):
        self.phase = (self.phase + 0.025) % 1.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        centre = QPointF(self.rect().center())
        ring = QColor(RED)
        ring.setAlphaF(0.6 * (1 - self.phase))
        painter.setPen(Qt.NoPen)
        painter.setBrush(ring)
        radius = 3.5 + self.phase * (self.width() / 2 - 3.5)
        painter.drawEllipse(centre, radius, radius)
        painter.setBrush(QColor(RED))
        painter.drawEllipse(centre, 3.5, 3.5)


class Orb(QWidget):
    """The small floating bubble the window shrinks into. Click to open, drag to move."""
    clicked = Signal()

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(84, 84)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Prism AI: click to open")
        self.sharing = False
        self.phase = 0.0
        self.press = None
        self.moved = False
        self.screen_icon = icon("prism", TEAL_TEXT, 28).pixmap(28, 28)
        self.timer = QTimer(self, interval=40, timeout=self.tick)
        self.timer.start()

    def set_sharing(self, on):
        self.sharing = on
        self.update()

    def tick(self):
        if self.sharing:
            self.phase = (self.phase + 0.02) % 1.0
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        centre = QPointF(self.rect().center())
        if self.sharing:
            ring = QColor("#ef4444")
            ring.setAlphaF(0.55 * (1 - self.phase))
            painter.setPen(Qt.NoPen)
            painter.setBrush(ring)
            radius = 30 + self.phase * 11
            painter.drawEllipse(centre, radius, radius)
        painter.setPen(QPen(QColor("#ef4444" if self.sharing else "#2a3646"), 3))
        painter.setBrush(QColor("#111a24"))
        painter.drawEllipse(centre, 29, 29)
        painter.drawPixmap(int(centre.x()) - 14, int(centre.y()) - 14, self.screen_icon)

    def mousePressEvent(self, event):
        self.press = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        self.moved = False

    def mouseMoveEvent(self, event):
        if self.press is not None:
            target = event.globalPosition().toPoint() - self.press
            if (target - self.pos()).manhattanLength() > 3:
                self.moved = True
                self.move(target)

    def mouseReleaseEvent(self, event):
        if not self.moved:
            self.clicked.emit()
        self.press = None
