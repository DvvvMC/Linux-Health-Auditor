"""Command-line interface and audit orchestration for Linux Health Auditor."""

import argparse
import sys
from pathlib import Path
from typing import Callable, Sequence

try:
    from .system_info import collect_system_info
    from .disk_audit import collect_disk_info, collect_block_devices
    from .service_audit import collect_services
    from .user_audit import collect_user_audit
    from .network_audit import collect_network_audit
    from .login_audit import collect_login_history
    from .failed_service_audit import collect_failed_service_details
    from .report_engine import AuditReportData, build_markdown_report
except ImportError:  # Support execution with src/ on sys.path.
    from system_info import collect_system_info
    from disk_audit import collect_disk_info, collect_block_devices
    from service_audit import collect_services
    from user_audit import collect_user_audit
    from network_audit import collect_network_audit
    from login_audit import collect_login_history
    from failed_service_audit import collect_failed_service_details
    from report_engine import AuditReportData, build_markdown_report


AUDIT_OPTIONS = (
    "system",
    "disk",
    "services",
    "users",
    "network",
    "login_history",
    "failed_services",
)


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="linux-health-auditor",
        description="Read-only Linux system health auditing and Markdown reporting.",
    )
    parser.add_argument("--system", action="store_true", help="Audit system information.")
    parser.add_argument("--disk", action="store_true", help="Audit filesystems and block devices.")
    parser.add_argument("--services", action="store_true", help="Audit systemd service states.")
    parser.add_argument("--users", action="store_true", help="Audit local users and sudo configuration.")
    parser.add_argument("--network", action="store_true", help="Audit interfaces, routes, DNS, and listeners.")
    parser.add_argument("--login-history", action="store_true", help="Audit successful and failed login history.")
    parser.add_argument("--failed-services", action="store_true", help="Collect diagnostics for failed systemd services.")
    parser.add_argument("--all", action="store_true", help="Run every available audit (the default).")
    parser.add_argument(
        "--output",
        type=Path,
        metavar="FILE",
        help="Write the Markdown report to FILE instead of standard output.",
    )
    return parser


def _collect_section(
    name: str,
    collector: Callable[[], object],
    results: dict[str, object],
    notes: list[str],
) -> None:
    """Run one collector without allowing its failure to abort other sections."""
    try:
        results[name] = collector()
    except Exception as error:  # Keep independent audits running after a section failure.
        notes.append(f"{name.replace('_', ' ').title()}: {type(error).__name__}: {error}")


def run_selected_audits(selected: set[str]) -> tuple[AuditReportData, bool]:
    """Collect selected audit sections and return report data plus partial-failure status."""
    results: dict[str, object] = {}
    notes: list[str] = []
    service_records = None

    if "system" in selected:
        _collect_section("system_info", collect_system_info, results, notes)

    if "disk" in selected:
        _collect_section("filesystems", collect_disk_info, results, notes)
        _collect_section("block_devices", collect_block_devices, results, notes)

    needs_services = "services" in selected or "failed_services" in selected
    if needs_services:
        try:
            service_records = collect_services()
            if "services" in selected:
                results["services"] = service_records
        except Exception as error:
            notes.append(f"Services: {type(error).__name__}: {error}")
            service_records = None

    if "users" in selected:
        _collect_section("user_audit", collect_user_audit, results, notes)

    if "network" in selected:
        _collect_section("network_audit", collect_network_audit, results, notes)

    if "login_history" in selected:
        _collect_section("login_history", collect_login_history, results, notes)

    if "failed_services" in selected:
        if service_records is None:
            notes.append(
                "Failed Services: skipped because the service inventory was unavailable."
            )
        else:
            _collect_section(
                "failed_services",
                lambda: collect_failed_service_details(services=service_records),
                results,
                notes,
            )

    data = AuditReportData(**results, collection_notes=tuple(notes))
    return data, bool(notes)


def selected_audits_from_args(args: argparse.Namespace) -> set[str]:
    """Resolve selected audit names; all audits run when no section is specified."""
    requested = {
        name for name in AUDIT_OPTIONS
        if getattr(args, name, False)
    }
    if args.all or not requested:
        return set(AUDIT_OPTIONS)
    return requested


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point. Returns 0 on success, 1 on partial/runtime failure."""
    parser = build_parser()
    args = parser.parse_args(argv)
    selected = selected_audits_from_args(args)

    report_data, has_errors = run_selected_audits(selected)
    report = build_markdown_report(report_data)

    if args.output is None:
        sys.stdout.write(report)
    else:
        try:
            args.output.write_text(report, encoding="utf-8")
        except OSError as error:
            print(f"Could not write report: {error}", file=sys.stderr)
            return 1
        print(f"Report written to: {args.output}")

    return 1 if has_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
