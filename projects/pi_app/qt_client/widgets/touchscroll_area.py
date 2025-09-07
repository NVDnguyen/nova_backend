from PyQt5.QtWidgets import QScrollArea, QApplication, QLabel, QVBoxLayout, QWidget
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QScroller


class TouchScrollArea(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)

        # Cho phép nhận gesture touch
        self.setAttribute(Qt.WA_AcceptTouchEvents, True)
        self.setWidgetResizable(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        scroller = QScroller.scroller(self.viewport())
        QScroller.grabGesture(self.viewport(), QScroller.LeftMouseButtonGesture)

        props = scroller.scrollerProperties()
        props.setScrollMetric(props.DecelerationFactor, 0.05)  
        props.setScrollMetric(props.DragStartDistance, 0.001)  
        scroller.setScrollerProperties(props)