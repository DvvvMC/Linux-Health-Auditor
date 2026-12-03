"""Main application window and navigation."""

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .dashboard import DashboardPage
from .workers import AuditWorker


NAVIGATION_ITEMS = (
    ("Dashboard", "dashboard"),
    ("System", "system"),
    ("Disk", "disk"),
    ("Services", "services"),
    ("Users & Sudo", "users"),
    ("Network", "network"),
    ("Login History", "login_history"),
    ("Reports", "reports"),
)


class PlaceholderPage(QWidget):
    """Temporary page used until an audit-specific view is implemented."""

    def __init__(self, title: str, description: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        heading = QLabel(title)
        heading.setStyleSheet("font-size: 20pt; font-weight: 700; color: #F9FAFB;")
        detail = QLabel(description)
        detail.setObjectName("mutedText")
        detail.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(detail)
        layout.addStretch()


class MainWindow(QMainWindow):
    """Top-level Dark Professional application window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("mainWindow")
        self.setWindowTitle("Linux Health Auditor")
        self.resize(1180, 760)
        self.setMinimumSize(900, 600)

        self.navigation_buttons: dict[str, QPushButton] = {}
        self.pages: dict[str, QWidget] = {}
        self._audit_thread: QThread | None = None
        self._audit_worker: AuditWorker | None = None
        self.last_report_data = None
        self.last_report = ""

        central = QWidget()
        central_layout = QHBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(14, 22, 14, 16)
        sidebar_layout.setSpacing(8)

        app_title = QLabel("Linux Health\nAuditor")
        app_title.setObjectName("appTitle")
        app_title.setContentsMargins(8, 0, 0, 14)
        sidebar_layout.addWidget(app_title)

        tagline = QLabel("SYSTEM INSPECTION")
        tagline.setObjectName("mutedText")
        tagline.setStyleSheet("font-size: 8pt; font-weight: 600; letter-spacing: 1px;")
        tagline.setContentsMargins(8, 0, 0, 8)
        sidebar_layout.addWidget(tagline)

        self.stack = QStackedWidget()
        self.stack.setObjectName("pageStack")

        dashboard = DashboardPage()
        self.pages["dashboard"] = dashboard
        self.stack.addWidget(dashboard)
        dashboard.run_audit_requested.connect(self.start_audit)

        descriptions = {
            "system": "Operating system, processor, and memory information.",
            "disk": "Filesystem capacity and block-device inventory.",
            "services": "systemd service states and failed-service diagnostics.",
            "users": "Local account and sudo configuration overview.",
            "network": "Interfaces, addresses, routes, DNS, and listening sockets.",
            "login_history": "Successful and failed login history.",
            "reports": "Preview and export the shared Markdown audit report.",
        }
        for key, label in NAVIGATION_ITEMS[1:]:
            page = PlaceholderPage(label, descriptions[key])
            self.pages[key] = page
            self.stack.addWidget(page)

        for label, key in NAVIGATION_ITEMS:
            button = QPushButton(label)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, page_key=key: self.show_page(page_key))
            self.navigation_buttons[key] = button
            sidebar_layout.addWidget(button)

        sidebar_layout.addStretch()
        version = QLabel("Read-only edition")
        version.setObjectName("mutedText")
        version.setContentsMargins(8, 8, 0, 0)
        sidebar_layout.addWidget(version)

        central_layout.addWidget(sidebar)
        central_layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.statusBar().showMessage("Ready · Read-only mode")
        self.show_page("dashboard")

    def show_page(self, page_key: str) -> None:
        """Switch the visible page and update the selected navigation item."""
        if page_key not in self.pages:
            raise KeyError(f"Unknown page: {page_key}")

        page = self.pages[page_key]
        self.stack.setCurrentWidget(page)
        for key, button in self.navigation_buttons.items():
            button.setChecked(key == page_key)

    def start_audit(self) -> None:
        """Start the shared audit orchestration in a dedicated QThread."""
        if self._audit_thread is not None:
            return

        self.pages["dashboard"].set_audit_running(True)
        self.statusBar().showMessage("Audit running…")

        thread = QThread(self)
        worker = AuditWorker()
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.completed.connect(self._on_audit_completed)
        worker.failed.connect(self._on_audit_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_audit_thread_finished)

        self._audit_thread = thread
        self._audit_worker = worker
        thread.start()

    def _on_audit_completed(self, report_data, report: str, has_errors: bool) -> None:
        """Receive completed audit data on the GUI thread."""
        self.last_report_data = report_data
        self.last_report = report
        self.pages["dashboard"].set_audit_running(False)
        self.pages["dashboard"].set_audit_summary(report_data, has_errors)
        if has_errors:
            self.statusBar().showMessage("Audit completed with collection warnings.")
        else:
            self.statusBar().showMessage("Audit completed successfully.")

    def _on_audit_failed(self, message: str) -> None:
        """Display an unexpected orchestration/reporting error."""
        self.pages["dashboard"].set_audit_running(False)
        self.pages["dashboard"].set_audit_error(message)
        self.statusBar().showMessage("Audit failed. See dashboard details.")

    def _on_audit_thread_finished(self) -> None:
        """Release thread references after Qt reports that the thread stopped."""
        self._audit_thread = None
        self._audit_worker = None
        self.pages["dashboard"].set_audit_running(False)
