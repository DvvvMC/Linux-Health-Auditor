"""Unit tests for the GUI background audit worker."""

import unittest
from unittest.mock import patch

try:
    from src.gui.workers import AuditWorker
except ImportError:  # pragma: no cover
    AuditWorker = None


@unittest.skipIf(AuditWorker is None, "PySide6 is not installed")
class AuditWorkerTests(unittest.TestCase):
    def test_worker_emits_report_and_partial_failure_status(self):
        report_data = object()
        report_text = "# Audit report"
        worker = AuditWorker()
        completed = []
        failed = []
        finished = []

        worker.completed.connect(lambda *args: completed.append(args))
        worker.failed.connect(failed.append)
        worker.finished.connect(lambda: finished.append(True))

        with (
            patch("src.gui.workers.run_selected_audits", return_value=(report_data, True)) as collect,
            patch("src.gui.workers.build_markdown_report", return_value=report_text) as render,
        ):
            worker.run()

        collect.assert_called_once()
        render.assert_called_once_with(report_data)
        self.assertEqual(completed, [(report_data, report_text, True)])
        self.assertEqual(failed, [])
        self.assertEqual(finished, [True])

    def test_worker_emits_failure_and_always_finishes(self):
        worker = AuditWorker()
        completed = []
        failed = []
        finished = []

        worker.completed.connect(lambda *args: completed.append(args))
        worker.failed.connect(failed.append)
        worker.finished.connect(lambda: finished.append(True))

        with patch(
            "src.gui.workers.run_selected_audits",
            side_effect=RuntimeError("collector failure"),
        ):
            worker.run()

        self.assertEqual(completed, [])
        self.assertEqual(failed, ["RuntimeError: collector failure"])
        self.assertEqual(finished, [True])


if __name__ == "__main__":
    unittest.main()
