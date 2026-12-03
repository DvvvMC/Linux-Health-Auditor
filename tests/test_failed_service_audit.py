"""Unit tests for failed systemd service analysis."""

import subprocess
import unittest
from unittest.mock import patch

from src.failed_service_audit import (
    MAX_JOURNAL_LINES,
    FailedServiceDetail,
    collect_failed_service_details,
    parse_journal_output,
    parse_systemctl_properties,
    run_journal_for_service,
    run_systemctl_show,
    sanitize_journal_message,
)
from src.service_audit import ServiceInfo


def make_service(name: str, state: str = "failed") -> ServiceInfo:
    return ServiceInfo(
        name=name,
        description="Test service",
        load_state="loaded",
        active_state=state,
        sub_state=state,
        unit_file_state="enabled",
        unit_file_preset="enabled",
        fragment_path="/usr/lib/systemd/system/" + name,
    )


class ParseSystemctlPropertiesTests(unittest.TestCase):
    def test_parses_expected_properties(self):
        output = (
            "Result=exit-code\n"
            "ExecMainCode=1\n"
            "ExecMainStatus=203\n"
            "FragmentPath=/etc/systemd/system/example.service\n"
            "ActiveEnterTimestamp=Mon 2026-10-12 10:00:00 UTC\n"
            "UnitFileState=enabled\n"
        )
        result = parse_systemctl_properties(output)
        self.assertEqual(result["Result"], "exit-code")
        self.assertEqual(result["ExecMainStatus"], "203")
        self.assertEqual(
            result["FragmentPath"], "/etc/systemd/system/example.service"
        )

    def test_preserves_equals_inside_value(self):
        self.assertEqual(
            parse_systemctl_properties("Result=custom=value\n")["Result"],
            "custom=value",
        )

    def test_empty_values_become_none(self):
        self.assertIsNone(parse_systemctl_properties("Result=\n")["Result"])

    def test_rejects_malformed_line(self):
        with self.assertRaisesRegex(ValueError, "Invalid systemctl"):
            parse_systemctl_properties("not-a-property")

    def test_rejects_unexpected_property(self):
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            parse_systemctl_properties("Names=example.service")


class JournalParsingTests(unittest.TestCase):
    def test_parses_and_sanitizes_messages(self):
        output = (
            "Oct 12 10:00:00 host app: startup failed\n"
            "Oct 12 10:00:01 host app: password=hunter2 token:abc123\n"
        )
        result = parse_journal_output(output)
        self.assertEqual(len(result), 2)
        self.assertIn("startup failed", result[0])
        self.assertNotIn("hunter2", result[1])
        self.assertNotIn("abc123", result[1])
        self.assertIn("[REDACTED]", result[1])

    def test_limits_number_of_lines(self):
        output = "\n".join(f"line {index}" for index in range(30))
        result = parse_journal_output(output)
        self.assertEqual(len(result), MAX_JOURNAL_LINES)
        self.assertEqual(result[0], "line 10")
        self.assertEqual(result[-1], "line 29")

    def test_ignores_blank_lines(self):
        self.assertEqual(parse_journal_output("\n  \n"), ())

    def test_truncates_long_messages(self):
        result = sanitize_journal_message("x" * 700)
        self.assertEqual(len(result), 500)
        self.assertTrue(result.endswith("..."))


class CommandExecutionTests(unittest.TestCase):
    @patch("src.failed_service_audit.subprocess.run")
    def test_systemctl_show_uses_fixed_properties_and_safe_args(self, mock_run):
        mock_run.return_value = subprocess.CompletedProcess(
            args=["systemctl"], returncode=0, stdout="Result=exit-code\n", stderr=""
        )
        self.assertEqual(run_systemctl_show("example.service"), "Result=exit-code\n")
        args, kwargs = mock_run.call_args
        self.assertEqual(args[0][:3], ["systemctl", "show", "example.service"])
        self.assertIn("--property=Result", args[0])
        self.assertTrue(kwargs["check"])
        self.assertTrue(kwargs["capture_output"])
        self.assertEqual(kwargs["timeout"], 10)
        self.assertNotIn("shell", kwargs)

    @patch("src.failed_service_audit.subprocess.run")
    def test_journal_command_is_bounded_and_safe(self, mock_run):
        mock_run.return_value = subprocess.CompletedProcess(
            args=["journalctl"], returncode=0, stdout="one line\n", stderr=""
        )
        self.assertEqual(run_journal_for_service("example.service"), "one line\n")
        args, kwargs = mock_run.call_args
        self.assertEqual(args[0][:3], ["journalctl", "--unit", "example.service"])
        self.assertIn("--lines", args[0])
        self.assertIn(str(MAX_JOURNAL_LINES), args[0])
        self.assertIn("--no-pager", args[0])
        self.assertTrue(kwargs["check"])
        self.assertEqual(kwargs["timeout"], 15)
        self.assertNotIn("shell", kwargs)


class FailedServiceCollectionTests(unittest.TestCase):
    @patch("src.failed_service_audit.run_journal_for_service", return_value="journal entry\n")
    @patch(
        "src.failed_service_audit.run_systemctl_show",
        return_value="Result=exit-code\nExecMainCode=1\nExecMainStatus=2\n",
    )
    def test_collects_only_failed_services(self, mock_show, mock_journal):
        services = [
            make_service("failed.service"),
            make_service("inactive.service", "inactive"),
            make_service("active.service", "active"),
        ]
        result = collect_failed_service_details(services)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].name, "failed.service")
        self.assertEqual(result[0].result, "exit-code")
        self.assertEqual(result[0].exec_main_status, "2")
        self.assertEqual(result[0].journal_messages, ("journal entry",))
        mock_show.assert_called_once_with("failed.service")
        mock_journal.assert_called_once_with("failed.service")

    @patch("src.failed_service_audit.run_journal_for_service", side_effect=PermissionError("denied"))
    @patch("src.failed_service_audit.run_systemctl_show", return_value="Result=timeout\n")
    def test_journal_error_does_not_discard_properties(self, mock_show, mock_journal):
        result = collect_failed_service_details([make_service("broken.service")])
        self.assertEqual(result[0].result, "timeout")
        self.assertEqual(result[0].journal_messages, ())
        self.assertEqual(len(result[0].collection_errors), 1)
        self.assertIn("journalctl", result[0].collection_errors[0])

    @patch("src.failed_service_audit.run_journal_for_service", return_value="journal entry\n")
    @patch("src.failed_service_audit.run_systemctl_show", side_effect=subprocess.TimeoutExpired("systemctl", 10))
    def test_show_error_does_not_discard_journal(self, mock_show, mock_journal):
        result = collect_failed_service_details([make_service("broken.service")])
        self.assertIsNone(result[0].result)
        self.assertEqual(result[0].journal_messages, ("journal entry",))
        self.assertIn("systemctl show", result[0].collection_errors[0])

    @patch("src.failed_service_audit.run_journal_for_service", return_value="")
    @patch("src.failed_service_audit.run_systemctl_show", return_value="")
    def test_empty_diagnostics_are_valid(self, mock_show, mock_journal):
        result = collect_failed_service_details([make_service("broken.service")])
        self.assertIsNone(result[0].result)
        self.assertEqual(result[0].journal_messages, ())
        self.assertEqual(result[0].collection_errors, ())

    @patch("src.failed_service_audit.collect_services")
    def test_uses_service_collector_when_not_supplied(self, mock_collect):
        mock_collect.return_value = [make_service("broken.service")]
        with patch(
            "src.failed_service_audit.run_systemctl_show", return_value="Result=exit-code\n"
        ), patch(
            "src.failed_service_audit.run_journal_for_service", return_value=""
        ):
            result = collect_failed_service_details()
        mock_collect.assert_called_once_with()
        self.assertEqual([item.name for item in result], ["broken.service"])

    def test_result_dataclass_fields(self):
        detail = FailedServiceDetail(
            name="x.service",
            result=None,
            exec_main_code=None,
            exec_main_status=None,
            fragment_path=None,
            active_enter_timestamp=None,
            unit_file_state=None,
            journal_messages=(),
            collection_errors=(),
        )
        self.assertEqual(detail.name, "x.service")


if __name__ == "__main__":
    unittest.main()
