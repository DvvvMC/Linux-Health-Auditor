"""Initial dashboard page for the graphical interface."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class MetricCard(QFrame):
    """Small dashboard card for a future audit metric."""

    def __init__(self, title: str, value: str = "Not collected", parent=None):
        super().__init__(parent)
        self.setObjectName("contentCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")
        self.value_label = QLabel(value)
        self.value_label.setObjectName("cardValue")

        layout.addWidget(title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value: str) -> None:
        """Update the displayed metric value."""
        self.value_label.setText(value)


class DashboardPage(QWidget):
    """Overview page; audit execution is connected in a later lesson."""

    run_audit_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("dashboardPage")

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(20)

        heading = QHBoxLayout()
        title_area = QVBoxLayout()
        title = QLabel("System Overview")
        title.setStyleSheet("font-size: 20pt; font-weight: 700; color: #F9FAFB;")
        subtitle = QLabel("Read-only health and configuration overview")
        subtitle.setObjectName("mutedText")
        title_area.addWidget(title)
        title_area.addWidget(subtitle)
        heading.addLayout(title_area)
        heading.addStretch()

        self.run_button = QPushButton("Run Audit")
        self.run_button.setObjectName("primaryButton")
        self.run_button.setEnabled(False)
        self.run_button.setToolTip("Audit execution will be connected in the next GUI lesson.")
        heading.addWidget(self.run_button)
        root.addLayout(heading)

        cards = QGridLayout()
        cards.setHorizontalSpacing(14)
        cards.setVerticalSpacing(14)
        self.metric_cards = {
            "system": MetricCard("SYSTEM", "Not collected"),
            "cpu": MetricCard("CPU", "Not collected"),
            "memory": MetricCard("MEMORY", "Not collected"),
            "storage": MetricCard("STORAGE", "Not collected"),
        }
        positions = [(0, 0), (0, 1), (1, 0), (1, 1)]
        for (key, card), (row, column) in zip(self.metric_cards.items(), positions):
            cards.addWidget(card, row, column)
        root.addLayout(cards)

        info = QFrame()
        info.setObjectName("contentCard")
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(18, 16, 18, 16)
        info_title = QLabel("Audit workspace")
        info_title.setStyleSheet("font-size: 12pt; font-weight: 600;")
        info_text = QLabel(
            "The dashboard is ready. Audit data will appear here after the "
            "background worker is connected to the shared read-only Core."
        )
        info_text.setObjectName("mutedText")
        info_text.setWordWrap(True)
        info_layout.addWidget(info_title)
        info_layout.addWidget(info_text)
        root.addWidget(info)
        root.addStretch()

        self.run_button.clicked.connect(self.run_audit_requested.emit)
