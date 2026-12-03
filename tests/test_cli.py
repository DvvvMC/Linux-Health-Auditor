"""Tests for CLI argument handling and audit orchestration."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import cli


class CliSelectionTests(unittest.TestCase):
    def test_no_section_defaults_to_all_audits(self):
        args = cli.build_parser().parse_args([])
        self.assertEqual(cli.selected_audits_from_args(args), set(cli.AUDIT_OPTIONS))

    def test_explicit_sections_select_only_requested_audits(self):
        args = cli.build_parser().parse_args(["--disk", "--network"])
        self.assertEqual(
            cli.selected_audits_from_args(args),
            {"disk", "network"},
        )

    def test_all_selects_every_audit(self):
        args = cli.build_parser().parse_args(["--all", "--system"])
        self.assertEqual(cli.selected_audits_from_args(args), set(cli.AUDIT_OPTIONS))

    def test_invalid_argument_uses_argparse_exit_code_two(self):
        with self.assertRaises(SystemExit) as raised:
            cli.main(["--not-a-real-option"])
        self.assertEqual(raised.exception.code, 2)


class AuditOrchestrationTests(unittest.TestCase):
    def test_collector_failure_does_not_abort_other_sections(self):
        system_result = object()
        with (
            patch.object(cli, "collect_system_info", return_value=system_result),
            patch.object(cli, "collect_network_audit", side_effect=PermissionError("denied")),
        ):
            data, has_errors = cli.run_selected_audits({"system", "network"})

        self.assertIs(data.system_info, system_result)
        self.assertIsNone(data.network_audit)
        self.assertTrue(has_errors)
        self.assertTrue(any("Network Audit" in note for note in data.collection_notes))

    def test_failed_service_audit_reuses_service_inventory(self):
        service_records = [object()]
        failed_details = [object()]
        with (
            patch.object(cli, "collect_services", return_value=service_records) as services,
            patch.object(
                cli,
                "collect_failed_service_details",
                return_value=failed_details,
            ) as failed,
        ):
            data, has_errors = cli.run_selected_audits({"failed_services"})

        services.assert_called_once_with()
        failed.assert_called_once_with(services=service_records)
        self.assertEqual(data.failed_services, failed_details)
        self.assertFalse(has_errors)
        self.assertIsNone(data.services)

    def test_service_inventory_error_is_recorded_and_failed_audit_continues(self):
        with (
            patch.object(cli, "collect_services", side_effect=OSError("systemctl unavailable")),
            patch.object(cli, "collect_failed_service_details") as failed,
        ):
            data, has_errors = cli.run_selected_audits({"services", "failed_services"})

        failed.assert_not_called()
        self.assertIsNone(data.services)
        self.assertIsNone(data.failed_services)
        self.assertTrue(has_errors)
        self.assertTrue(any("Services:" in note for note in data.collection_notes))
        self.assertTrue(any("skipped" in note for note in data.collection_notes))


class CliOutputTests(unittest.TestCase):
    def test_report_is_written_only_when_output_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "audit.md"
            with (
                patch.object(cli, "run_selected_audits", return_value=(object(), False)),
                patch.object(cli, "build_markdown_report", return_value="# Report\n"),
                contextlib.redirect_stdout(io.StringIO()) as stdout,
            ):
                exit_code = cli.main(["--system", "--output", str(output_path)])

            self.assertEqual(exit_code, 0)
            self.assertEqual(output_path.read_text(encoding="utf-8"), "# Report\n")
            self.assertIn("Report written to:", stdout.getvalue())

    def test_stdout_receives_report_without_an_extra_newline(self):
        with (
            patch.object(cli, "run_selected_audits", return_value=(object(), False)),
            patch.object(cli, "build_markdown_report", return_value="# Report\n"),
            contextlib.redirect_stdout(io.StringIO()) as stdout,
        ):
            exit_code = cli.main(["--system"])

        self.assertEqual(exit_code, 0)
        self.assertEqual(stdout.getvalue(), "# Report\n")

    def test_partial_failure_returns_exit_code_one(self):
        with (
            patch.object(cli, "run_selected_audits", return_value=(object(), True)),
            patch.object(cli, "build_markdown_report", return_value="# Partial report\n"),
            contextlib.redirect_stdout(io.StringIO()) as stdout,
        ):
            exit_code = cli.main(["--system"])

        self.assertEqual(exit_code, 1)
        self.assertEqual(stdout.getvalue(), "# Partial report\n")

    def test_output_write_error_returns_exit_code_one(self):
        with (
            patch.object(cli, "run_selected_audits", return_value=(object(), False)),
            patch.object(cli, "build_markdown_report", return_value="# Report\n"),
            patch.object(Path, "write_text", side_effect=PermissionError("denied")),
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            exit_code = cli.main(["--system", "--output", "/restricted/report.md"])

        self.assertEqual(exit_code, 1)
        self.assertIn("Could not write report", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
