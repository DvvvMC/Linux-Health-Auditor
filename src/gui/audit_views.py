"""Reusable read-only views for structured audit results and Markdown reports."""

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

try:
    from ..report_engine import AuditReportData, build_markdown_report
except ImportError:  # pragma: no cover
    from report_engine import AuditReportData, build_markdown_report


SECTION_FIELDS = {
    "system": ("system_info",),
    "disk": ("filesystems", "block_devices"),
    "services": ("services", "failed_services"),
    "users": ("user_audit",),
    "network": ("network_audit",),
    "login_history": ("login_history",),
}


class AuditResultPage(QWidget):
    """Display one audit domain using the shared Markdown report renderer."""

    def __init__(self, title: str, section_key: str, parent=None):
        super().__init__(parent)
        self.section_key = section_key
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(12)

        heading = QLabel(title)
        heading.setStyleSheet("font-size: 20pt; font-weight: 700; color: #F9FAFB;")
        self.status_label = QLabel("No audit data yet. Run an audit from Dashboard.")
        self.status_label.setObjectName("mutedText")
        self.viewer = QPlainTextEdit()
        self.viewer.setObjectName(f"{section_key}ResultViewer")
        self.viewer.setReadOnly(True)
        self.viewer.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.viewer.setPlaceholderText("Audit results will appear here.")

        layout.addWidget(heading)
        layout.addWidget(self.status_label)
        layout.addWidget(self.viewer, 1)

    def set_audit_data(self, report_data) -> None:
        """Render only this page's structured section through the shared engine."""
        fields = SECTION_FIELDS[self.section_key]
        selected = {name: getattr(report_data, name) for name in fields}
        if not any(value is not None for value in selected.values()):
            self.viewer.setPlainText("No data was collected for this section.")
            self.status_label.setText("Section unavailable or not collected.")
            return

        section_report = build_markdown_report(AuditReportData(
            **selected,
            collection_notes=report_data.collection_notes,
        ))
        self.viewer.setPlainText(section_report)
        self.status_label.setText("Read-only audit results · rendered by shared report engine")


class ReportPage(QWidget):
    """Preview and explicitly export the complete shared Markdown report."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.report_text = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(12)

        heading_row = QHBoxLayout()
        heading = QLabel("Audit Report")
        heading.setStyleSheet("font-size: 20pt; font-weight: 700; color: #F9FAFB;")
        heading_row.addWidget(heading)
        heading_row.addStretch()

        self.export_button = QPushButton("Export Markdown")
        self.export_button.setObjectName("primaryButton")
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self.export_report)
        heading_row.addWidget(self.export_button)

        self.status_label = QLabel("Run an audit to generate a report.")
        self.status_label.setObjectName("mutedText")
        self.viewer = QPlainTextEdit()
        self.viewer.setObjectName("markdownReportViewer")
        self.viewer.setReadOnly(True)
        self.viewer.setPlaceholderText("The generated Markdown report will appear here.")

        layout.addLayout(heading_row)
        layout.addWidget(self.status_label)
        layout.addWidget(self.viewer, 1)

    def set_report(self, report: str) -> None:
        """Set the report preview without writing to disk."""
        self.report_text = report
        self.viewer.setPlainText(report)
        self.export_button.setEnabled(bool(report.strip()))
        self.status_label.setText("Generated report · review sensitive system details before sharing")

    def export_report(self) -> None:
        """Write report only after the user explicitly chooses a destination."""
        if not self.report_text:
            return
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export Markdown Report",
            "linux-health-audit-report.md",
            "Markdown files (*.md);;Text files (*.txt);;All files (*)",
        )
        if not filename:
            return
        try:
            Path(filename).write_text(self.report_text, encoding="utf-8")
        except OSError as error:
            QMessageBox.warning(self, "Export failed", f"Could not write report:\n{error}")
            self.status_label.setText("Export failed.")
            return
        self.status_label.setText(f"Report exported to {filename}")
