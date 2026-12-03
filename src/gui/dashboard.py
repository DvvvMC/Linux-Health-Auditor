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
    """Overview page connected to the shared audit worker."""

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
        self.run_button.setEnabled(True)
        self.run_button.setToolTip("Run the selected read-only system audits.")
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
        info_layout.setSpacing(8)
        info_title = QLabel("Audit workspace")
        info_title.setStyleSheet("font-size: 12pt; font-weight: 600;")
        self.info_text = QLabel(
            "Run an audit to collect system information and generate the shared Markdown report."
        )
        self.info_text.setObjectName("mutedText")
        self.info_text.setWordWrap(True)
        info_layout.addWidget(info_title)
        info_layout.addWidget(self.info_text)
        root.addWidget(info)
        root.addStretch()

        self.run_button.clicked.connect(self.run_audit_requested.emit)

    def set_audit_running(self, running: bool) -> None:
        """Update controls while the worker is active."""
        self.run_button.setEnabled(not running)
        self.run_button.setText("Auditing…" if running else "Run Audit")

    def set_audit_summary(self, report_data, has_errors: bool) -> None:
        """Show a concise completion summary without duplicating audit logic."""
        system = report_data.system_info
        if system is not None:
            self.metric_cards["system"].set_value(system.os_name or "Reported")
            self.metric_cards["cpu"].set_value(system.cpu_model or "Reported")
            if system.memory_total_kib:
                memory_gib = system.memory_total_kib / (1024 ** 2)
                self.metric_cards["memory"].set_value(f"{memory_gib:.2f} GiB")
        filesystems = report_data.filesystems
        if filesystems is not None:
            self.metric_cards["storage"].set_value(f"{len(filesystems)} filesystem(s)")
        note_count = len(report_data.collection_notes)
        state = "completed with warnings" if has_errors else "completed successfully"
        self.info_text.setText(
            f"Audit {state}. {note_count} collection note(s). "
            "Open Reports to access the generated Markdown report."
        )

    def set_audit_error(self, message: str) -> None:
        """Show an unexpected worker error."""
        self.info_text.setText(f"Audit failed: {message}")
