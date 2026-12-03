"""Unit tests for the read-only login history audit."""

import subprocess
import unittest
from unittest.mock import patch

from src.login_audit import (
    collect_login_history,
    parse_login_history,
    run_last,
    run_lastb,
)


SAMPLE_LAST = (
    "alice   pts/0        192.0.2.10      Tue Dec  3 10:00:00 2024 - Tue Dec  3 10:30:00 2024  (00:30)\n"
    "bob     tty2                          Tue Dec  3 09:00:00 2024 - still logged in\n"
    "reboot  system boot  6.8.0-test       Tue Dec  3 08:00:00 2024 - still running\n"
    "wtmp begins Tue Dec  3 08:00:00 2024\n"
)

SAMPLE_LASTB = (
    "mallory ssh:notty    198.51.100.77   Tue Dec  3 11:00:00 2024 - Tue Dec  3 11:00:00 2024  (00:00)\n"
    "btmp begins Tue Dec  3 11:00:00 2024\n"
)


class ParseLoginHistoryTests(unittest.TestCase):
    def test_parses_remote_successful_login(self):
        result = parse_login_history(SAMPLE_LAST, source="successful")

        self.assertEqual(len(result), 3)
        self.assertEqual(result[0].username, "alice")
        self.assertEqual(result[0].terminal, "pts/0")
        self.assertEqual(result[0].remote_host, "192.0.2.10")
        self.assertEqual(result[0].started_at.isoformat(), "2024-12-03T10:00:00")
        self.assertEqual(result[0].ended_at.isoformat(), "2024-12-03T10:30:00")
        self.assertEqual(result[0].duration, "00:30")
        self.assertEqual(result[0].status, "ended")
        self.assertEqual(result[0].source, "successful")

    def test_parses_local_session_without_host(self):
        result = parse_login_history(SAMPLE_LAST)

        self.assertIsNone(result[1].remote_host)
        self.assertIsNone(result[1].ended_at)
        self.assertEqual(result[1].status, "logged_in")

    def test_identifies_reboot_record(self):
        result = parse_login_history(SAMPLE_LAST)

        self.assertEqual(result[2].username, "reboot")
        self.assertEqual(result[2].status, "reboot")

    def test_parses_failed_login_source(self):
        result = parse_login_history(SAMPLE_LASTB, source="failed")

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].username, "mallory")
        self.assertEqual(result[0].remote_host, "198.51.100.77")
        self.assertEqual(result[0].source, "failed")

    def test_ignores_empty_and_log_boundary_lines(self):
        result = parse_login_history("\n\nwtmp begins Tue Dec  3 08:00:00 2024\n")
        self.assertEqual(result, [])

    def test_rejects_unknown_source(self):
        with self.assertRaisesRegex(ValueError, "source must be"):
            parse_login_history(SAMPLE_LAST, source="unknown")

    def test_rejects_malformed_row(self):
        with self.assertRaisesRegex(ValueError, "Invalid login-history row"):
            parse_login_history("this is not a valid row")

    def test_rejects_invalid_timestamp(self):
        output = "alice pts/0 192.0.2.1 Tue Dec 3 99:99:99 2024 - still logged in"
        with self.assertRaisesRegex(ValueError, "Invalid login-history timestamp"):
            parse_login_history(output)

    def test_rejects_missing_end_marker(self):
        output = "alice pts/0 192.0.2.1 Tue Dec 3 10:00:00 2024 still logged in"
        with self.assertRaisesRegex(ValueError, "Missing end marker"):
            parse_login_history(output)


class LoginHistoryCommandTests(unittest.TestCase):
    @patch("src.login_audit.subprocess.run")
    def test_last_uses_safe_command_and_fixed_locale(self, mock_run):
        mock_run.return_value = subprocess.CompletedProcess(
            args=["last"], returncode=0, stdout=SAMPLE_LAST, stderr=""
        )

        self.assertEqual(run_last(), SAMPLE_LAST)
        args, kwargs = mock_run.call_args
        self.assertEqual(args[0], ["last", "-F", "-w", "-i"])
        self.assertTrue(kwargs["check"])
        self.assertTrue(kwargs["capture_output"])
        self.assertEqual(kwargs["timeout"], 15)
        self.assertEqual(kwargs["env"]["LC_ALL"], "C")
        self.assertNotIn("shell", kwargs)

    @patch("src.login_audit.subprocess.run")
    def test_lastb_uses_expected_command(self, mock_run):
        mock_run.return_value = subprocess.CompletedProcess(
            args=["lastb"], returncode=0, stdout=SAMPLE_LASTB, stderr=""
        )

        self.assertEqual(run_lastb(), SAMPLE_LASTB)
        self.assertEqual(mock_run.call_args.args[0], ["lastb", "-F", "-w", "-i"])

    @patch("src.login_audit.run_lastb", side_effect=PermissionError("permission denied"))
    @patch("src.login_audit.run_last", return_value=SAMPLE_LAST)
    def test_collection_keeps_successful_history_when_btmp_is_unreadable(
        self, mock_last, mock_lastb
    ):
        result = collect_login_history()

        self.assertEqual(len(result.successful_logins), 3)
        self.assertEqual(result.failed_logins, ())
        self.assertIsNone(result.successful_error)
        self.assertIn("permission denied", result.failed_error)
        mock_last.assert_called_once_with()
        mock_lastb.assert_called_once_with()

    @patch("src.login_audit.run_lastb", return_value=SAMPLE_LASTB)
    @patch("src.login_audit.run_last", return_value=SAMPLE_LAST)
    def test_collects_both_history_sources(self, mock_last, mock_lastb):
        result = collect_login_history()

        self.assertEqual(len(result.successful_logins), 3)
        self.assertEqual(len(result.failed_logins), 1)
        self.assertIsNone(result.successful_error)
        self.assertIsNone(result.failed_error)


if __name__ == "__main__":
    unittest.main()
