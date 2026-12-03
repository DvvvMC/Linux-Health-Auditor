"""Structural tests for the PySide6 graphical interface."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    from src.gui.main_window import MainWindow
    PYSIDE6_AVAILABLE = True
except ImportError:
    QApplication = None
    MainWindow = None
    PYSIDE6_AVAILABLE = False


@unittest.skipUnless(PYSIDE6_AVAILABLE, "PySide6 is not installed")
class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = MainWindow()

    def tearDown(self):
        if self.window._audit_thread is not None:
            self.window._audit_thread.quit()
            self.window._audit_thread.wait(2000)
        self.window.close()
        self.window.deleteLater()

    def test_window_has_expected_title_and_minimum_size(self):
        self.assertEqual(self.window.windowTitle(), "Linux Health Auditor")
        self.assertGreaterEqual(self.window.minimumWidth(), 900)
        self.assertGreaterEqual(self.window.minimumHeight(), 600)

    def test_dashboard_is_initial_page(self):
        self.assertEqual(self.window.stack.currentWidget(), self.window.pages["dashboard"])

    def test_all_navigation_pages_are_registered(self):
        expected = {
            "dashboard", "system", "disk", "services",
            "users", "network", "login_history", "reports",
        }
        self.assertEqual(set(self.window.pages), expected)
        self.assertEqual(set(self.window.navigation_buttons), expected)

    def test_navigation_changes_page_and_checked_button(self):
        self.window.show_page("network")
        self.assertEqual(self.window.stack.currentWidget(), self.window.pages["network"])
        self.assertTrue(self.window.navigation_buttons["network"].isChecked())
        self.assertFalse(self.window.navigation_buttons["dashboard"].isChecked())

    def test_unknown_page_is_rejected(self):
        with self.assertRaises(KeyError):
            self.window.show_page("not-a-page")

    def test_dashboard_run_button_is_enabled(self):
        self.assertTrue(self.window.pages["dashboard"].run_button.isEnabled())

    def test_dashboard_running_state_disables_button(self):
        dashboard = self.window.pages["dashboard"]
        dashboard.set_audit_running(True)
        self.assertFalse(dashboard.run_button.isEnabled())
        self.assertEqual(dashboard.run_button.text(), "Auditing…")

    def test_dashboard_summary_uses_structured_core_results(self):
        from types import SimpleNamespace

        dashboard = self.window.pages["dashboard"]
        report_data = SimpleNamespace(
            system_info=SimpleNamespace(
                os_name="Linux Mint", cpu_model="Test CPU", memory_total_kib=1024 * 1024
            ),
            filesystems=[object(), object()],
            collection_notes=("one warning",),
        )
        dashboard.set_audit_summary(report_data, True)
        self.assertEqual(dashboard.metric_cards["system"].value_label.text(), "Linux Mint")
        self.assertEqual(dashboard.metric_cards["cpu"].value_label.text(), "Test CPU")
        self.assertEqual(dashboard.metric_cards["memory"].value_label.text(), "1.00 GiB")
        self.assertEqual(dashboard.metric_cards["storage"].value_label.text(), "2 filesystem(s)")
        self.assertIn("completed with warnings", dashboard.info_text.text())


if __name__ == "__main__":
    unittest.main()
