"""Background worker for running the shared read-only audit orchestration."""

from PySide6.QtCore import QObject, Signal

try:
    from ..cli import AUDIT_OPTIONS, run_selected_audits
    from ..report_engine import build_markdown_report
except ImportError:  # pragma: no cover - supports src/ on sys.path
    from cli import AUDIT_OPTIONS, run_selected_audits
    from report_engine import build_markdown_report


class AuditWorker(QObject):
    """Run all audit sections away from the GUI thread."""

    completed = Signal(object, str, bool)
    failed = Signal(str)
    finished = Signal()

    def run(self) -> None:
        """Collect audit data and build the shared Markdown report."""
        try:
            report_data, has_errors = run_selected_audits(set(AUDIT_OPTIONS))
            report = build_markdown_report(report_data)
            self.completed.emit(report_data, report, has_errors)
        except Exception as error:
            self.failed.emit(f"{type(error).__name__}: {error}")
        finally:
            self.finished.emit()
