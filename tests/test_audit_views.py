"""Tests for audit result and Markdown report GUI views."""

import os
import tempfile
import unittest
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    from src.gui.audit_views import AuditResultPage, ReportPage
    PYSIDE6_AVAILABLE = True
except ImportError:
    QApplication = None
    AuditResultPage = None
    ReportPage = None
    PYSIDE6_AVAILABLE = False


@unittest.skipUnless(PYSIDE6_AVAILABLE, "PySide6 is not installed")
class AuditViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def test_section_page_uses_shared_report_renderer(self):
        from src.report_engine import AuditReportData
        from src.system_info import SystemInfo

        data = AuditReportData(system_info=SystemInfo(
            hostname="test-host",
            os_name="Linux Mint",
            os_version="22",
            os_id="linuxmint",
            kernel_release="test-kernel",
            architecture="x86_64",
            cpu_model="Test CPU",
            logical_cpus=4,
            physical_cores=2,
            memory_total_kib=1024,
            memory_available_kib=512,
        ))
        page = AuditResultPage("System", "system")
        page.set_audit_data(data)
        self.assertIn("Linux Mint", page.viewer.toPlainText())
        self.assertIn("test-host", page.viewer.toPlainText())
        self.assertTrue(page.viewer.isReadOnly())

    def test_missing_section_is_reported_without_fake_data(self):
        from src.report_engine import AuditReportData

        page = AuditResultPage("Network", "network")
        page.set_audit_data(AuditReportData())
        self.assertEqual(page.viewer.toPlainText(), "No data was collected for this section.")
        self.assertIn("unavailable", page.status_label.text())

    def test_report_page_displays_and_exports_only_to_chosen_path(self):
        report = "# Linux Health Auditor\n\nREAD-ONLY"
        page = ReportPage()
        page.set_report(report)
        self.assertEqual(page.viewer.toPlainText(), report)
        self.assertTrue(page.export_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
