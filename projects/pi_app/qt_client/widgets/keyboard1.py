from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout, QPushButton
)
from PyQt5.QtCore import Qt, QEvent

class AutoClosePopup(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        # Make it a top-level popup (auto-closes on many platforms)
        self.setWindowFlags(self.windowFlags() | Qt.Popup | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        # Optional: prettier rounded look handled elsewhere
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        # Install a global filter so we can catch clicks anywhere
        app = QApplication.instance()
        if app:
            app.installEventFilter(self)
        self._app = app

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        # Close when we lose keyboard focus
        self.close()

    def event(self, ev):
        # Some platforms send WindowDeactivate rather than focusOut — handle that too
        if ev.type() == QEvent.WindowDeactivate:
            self.close()
            return True
        return super().event(ev)

    def keyPressEvent(self, ev):
        # Esc closes
        if ev.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(ev)

    def eventFilter(self, obj, ev):
        # Global mouse press: if click is outside this popup, close it
        if ev.type() == QEvent.MouseButtonPress:
            # Only act if the popup is visible
            if self.isVisible():
                # Use globalPos for correctness across screens
                gp = ev.globalPos()
                # If the click is not inside our widget (or any of its children), close
                if not self.geometry().contains(gp):
                    # But ensure the click wasn't on a child widget that uses a different parent
                    # The safest check: find widget at global pos and see if it's our widget or child
                    w = QApplication.widgetAt(gp)
                    if w is None or not (w is self or self.isAncestorOf(w)):
                        # Close and eat event so other handlers don't act on it (optional)
                        self.close()
                        # Do NOT return True here; let the event propagate if needed
        return super().eventFilter(obj, ev)

    def closeEvent(self, ev):
        # Clean up installed filter
        if self._app:
            try:
                self._app.removeEventFilter(self)
            except Exception:
                pass
        super().closeEvent(ev)

from PyQt5 import QtWidgets, QtGui, QtCore
import threading
import time


class KeyButton(QtWidgets.QPushButton):
    """ KeyButton class to be used by AlphaNeumericVirtualKeyboard class """
    key_button_clicked_signal = QtCore.pyqtSignal(str)

    def __init__(self, key, parent=None):
        super(KeyButton, self).__init__(parent)
        self._key = key
        self.set_key(key)
        self.clicked.connect(self.emit_key)
        self.setStyleSheet("""
            QPushButton {
                background-color: rgba(50, 50, 50, 200);
                color: white;
                font-size: 22px;
                border-radius: 10px;
                padding: 10px;
            }
            QPushButton:pressed {
                background-color: rgba(29, 150, 255, 220);
            }
        """)
        self.setFocusPolicy(QtCore.Qt.NoFocus)

    def set_key(self, key):
        self._key = key
        if key == ' ':
            self.setText('Space')
        elif key == '  ':
            self.setText('Enter')
        else:
            self.setText(key)

    def emit_key(self):
        self.key_button_clicked_signal.emit(str(self._key))

    def keyDisabled(self, flag):
        self.setDisabled(flag)

from PyQt5 import QtWidgets, QtGui, QtCore
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QGraphicsDropShadowEffect
class _AlphaNeumericVirtualKeyboard(QWidget):
    focusChanged = pyqtSignal(bool)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focusChanged.emit(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.focusChanged.emit(False)

    def __init__(self, source, x_pos=0, y_pos=0, parent=None):
        super(_AlphaNeumericVirtualKeyboard, self).__init__(parent)
        self.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)

        #  screen size
        screen_width = 800
        screen_height = 480

        # keyboard position and size
        kb_width = 800
        kb_height = 160
        x_pos = 50 
        y_pos = screen_height - kb_height - 120  
        self.setGeometry(x_pos, y_pos, kb_width, kb_height)


        # Nền đen trong suốt
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(0,0,0,200);
                border-radius: 12px;
            }
            QPushButton {
                font-size: 16px;
                font-weight: bold;
                color: white;
                background-color: rgba(50,50,50,180);
                border: 1px solid #666;
                border-radius: 8px;
                padding: 5px;
            }
            QPushButton:pressed {
                background-color: rgba(29,150,255,200);
            }
        """)

        self.caps_state = False
        self.source = source
        self.parent = parent
        self.keys_layout = QtWidgets.QGridLayout(self)
        self.keys_layout.setSpacing(5)
        self.keys_layout.setContentsMargins(5, 5, 5, 5)
        # 
        for i in range(12):  # max 12 cột
            self.keys_layout.setColumnStretch(i, 1)
        for j in range(5):   # 5 hàng
            self.keys_layout.setRowStretch(j, 1)
            
        self.array_buttons = [[0 for _ in range(12)] for _ in range(5)]

        # Nút đặc biệt
        self.back_button = KeyButton('⌫', self)
        self.caps_button = KeyButton('⇪', self)
        self.close_button = KeyButton('✖', self)

        # Layout phím (lower & caps)
        self.key_list_by_lines_lower = [
            ['1','2','3','4','5','6','7','8','9','0'],
            ['q','w','e','r','t','y','u','i','o','p'],
            ['a','s','d','f','g','h','j','k','l'],
            ['z','x','c','v','b','n','m','⌫','✖'],
            ['⇪',' ','Enter']
        ]
        self.key_list_by_lines_caps = [
            ['1','2','3','4','5','6','7','8','9','0'],
            ['Q','W','E','R','T','Y','U','I','O','P'],
            ['A','S','D','F','G','H','J','K','L'],
            ['Z','X','C','V','B','N','M','⌫','✖'],
            ['⇪',' ','Enter']
        ]

    def convert_to_caps(self):
        self.caps_state = not self.caps_state
        keys = self.key_list_by_lines_caps if self.caps_state else self.key_list_by_lines_lower
        for lineIndex, line in enumerate(keys):
            for keyIndex, key in enumerate(line):
                if key not in ('⌫','⇪','✖',' ','Enter'):
                    button = self.array_buttons[lineIndex][keyIndex]
                    button.setText(key)

    def display(self, source=None):
        if self.isHidden():
            for lineIndex, line in enumerate(self.key_list_by_lines_lower):
                for keyIndex, key in enumerate(line):
                    if isinstance(self.array_buttons[lineIndex][keyIndex], KeyButton):
                        continue
                    if key == ' ':
                        button = KeyButton(' ', self)
                        self.array_buttons[lineIndex][keyIndex] = button
                        self.keys_layout.addWidget(button, lineIndex, 1, 1, 6)
                        button.key_button_clicked_signal.connect(self.add_input_by_key)
                    elif key == 'Enter':
                        button = KeyButton('Enter', self)
                        self.array_buttons[lineIndex][keyIndex] = button
                        self.keys_layout.addWidget(button, lineIndex, 7, 1, 2)
                        button.key_button_clicked_signal.connect(self.add_input_by_key)
                    elif key == '⌫':
                        self.array_buttons[lineIndex][keyIndex] = self.back_button
                        self.keys_layout.addWidget(self.back_button, lineIndex, keyIndex)
                        self.back_button.key_button_clicked_signal.connect(self.backspace)
                    elif key == '⇪':
                        self.array_buttons[lineIndex][keyIndex] = self.caps_button
                        self.keys_layout.addWidget(self.caps_button, lineIndex, keyIndex)
                        self.caps_button.key_button_clicked_signal.connect(self.convert_to_caps)
                    elif key == '✖':
                        self.array_buttons[lineIndex][keyIndex] = self.close_button
                        self.keys_layout.addWidget(self.close_button, lineIndex, keyIndex)
                        self.close_button.key_button_clicked_signal.connect(self.close_handler)
                    else:
                        button = KeyButton(key, self)
                        self.array_buttons[lineIndex][keyIndex] = button
                        self.keys_layout.addWidget(button, lineIndex, keyIndex)
                        button.key_button_clicked_signal.connect(self.add_input_by_key)
            self.show()
        self.source = source

    def get_key(self, val):
        if val in ('Enter',' ','⌫','⇪','✖'):
            return val
        return val.upper() if self.caps_state else val.lower()

    def add_input_by_key(self, key):
        if not self.source:
            return
        key_to_add = self.get_key(key)
        if key_to_add == 'Enter':
            self._insert_text("\n")
        elif key_to_add == ' ':
            self._insert_text(" ")
        else:
            self._insert_text(key_to_add)

    def _insert_text(self, text):
        if isinstance(self.source, QtWidgets.QLineEdit):
            self.source.insert(text)
        elif isinstance(self.source, (QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit)):
            cursor = self.source.textCursor()
            cursor.insertText(text)
            self.source.setTextCursor(cursor)

    def backspace(self):
        press = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Backspace, QtCore.Qt.NoModifier)
        release = QtGui.QKeyEvent(QtCore.QEvent.KeyRelease, QtCore.Qt.Key_Backspace, QtCore.Qt.NoModifier)
        QtCore.QCoreApplication.postEvent(self.source, press)
        QtCore.QCoreApplication.postEvent(self.source, release)

    def close_handler(self):
        self.hide()



keyboard:"_AlphaNeumericVirtualKeyboard"=None


def get_keyboard(source, x_pos=None, y_pos=None, parent=None):
    global keyboard
    if x_pos is None or y_pos is None:
            screen = QtWidgets.QApplication.primaryScreen()
            screen_geom = screen.availableGeometry()
            x_pos=0
            y_pos=0
    if keyboard:
        w = keyboard
        if parent is not None and w.parent() != parent:
            keyboard.setParent(parent)
        if source is not None and w.source!=source:
            w.source=source
        return w
    # create new
    w = _AlphaNeumericVirtualKeyboard(source, x_pos, y_pos, parent)
    keyboard = w
    return w
class BackSpaceSignal(QtCore.QObject):
    signal = QtCore.pyqtSignal()


class SignalAnimation(QtCore.QObject):
    signal = QtCore.pyqtSignal(int)


class AnimationThread(QtCore.QThread):
    def __init__(self, signal, parent):
        super(AnimationThread, self).__init__(parent)
        self.signal = signal

    def run(self):
        for i in range(25):
            self.signal.emit(i + 1)
            time.sleep(0.01)



class KeyPressHandlerThread(QtCore.QThread):
    def __init__(self, signal, key, parent):
        super(KeyPressHandlerThread, self).__init__(parent)
        self.signal = signal
        self.key = key
        self.isKeyRelease = False
        self.threadIsStarted = False
        self.lock = threading.Lock()

    def setisKeyRelease(self, flag):
        with self.lock:
            self.isKeyRelease = flag

    def checkKeyRelease(self):
        with self.lock:
            return self.isKeyRelease

    def run(self):
        if self.key == '⌫':
            self.setisKeyRelease(False)
            self.signal.emit()
            time.sleep(1)
            while True:
                if not self.checkKeyRelease():
                    self.signal.emit()
                    time.sleep(0.05)
                else:
                    break
