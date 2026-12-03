"""Read-only analysis of failed systemd services."""

from dataclasses import dataclass
import re
import subprocess
from typing import Iterable

try:
    from .service_audit import ServiceInfo, collect_services
except ImportError:  # Support direct execution with src/ on sys.path.
    from service_audit import ServiceInfo, collect_services


DETAIL_PROPERTIES = (
    "Result",
    "ExecMainCode",
    "ExecMainStatus",
    "FragmentPath",
    "ActiveEnterTimestamp",
    "UnitFileState",
)
MAX_JOURNAL_LINES = 20
MAX_MESSAGE_LENGTH = 500
_SECRET_PATTERN = re.compile(
    r"(?i)\b(password|passwd|token|secret|api[_-]?key)\s*([=:])\s*([^\s,;]+)"
)


@dataclass
class FailedServiceDetail:
    """Bounded diagnostic information for one failed service."""

    name: str
    result: str | None
    exec_main_code: str | None
    exec_main_status: str | None
    fragment_path: str | None
    active_enter_timestamp: str | None
    unit_file_state: str | None
    journal_messages: tuple[str, ...]
    collection_errors: tuple[str, ...]


def run_systemctl_show(service_name: str) -> str:
    """Read selected systemd properties for a service."""
    command = [
        "systemctl",
        "show",
        service_name,
        "--no-pager",
        *(f"--property={name}" for name in DETAIL_PROPERTIES),
    ]
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    return completed.stdout


def run_journal_for_service(service_name: str) -> str:
    """Read only the latest bounded journal entries for a service."""
    command = [
        "journalctl",
        "--unit",
        service_name,
        "--no-pager",
        "--quiet",
        "--lines",
        str(MAX_JOURNAL_LINES),
        "--output=short-iso",
    ]
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    return completed.stdout


def parse_systemctl_properties(output: str) -> dict[str, str | None]:
    """Parse systemctl show KEY=VALUE output."""
    properties: dict[str, str | None] = {}

    for line_number, line in enumerate(output.splitlines(), start=1):
        if not line:
            continue
        if "=" not in line:
            raise ValueError(
                f"Invalid systemctl property output on line {line_number}"
            )

        key, value = line.split("=", 1)
        if not key or key not in DETAIL_PROPERTIES:
            raise ValueError(
                f"Unexpected systemctl property on line {line_number}"
            )
        properties[key] = value or None

    return properties


def sanitize_journal_message(message: str) -> str:
    """Redact common inline secret assignments and bound message length."""
    cleaned = _SECRET_PATTERN.sub(r"\1\2[REDACTED]", message)
    if len(cleaned) > MAX_MESSAGE_LENGTH:
        cleaned = cleaned[: MAX_MESSAGE_LENGTH - 3] + "..."
    return cleaned


def parse_journal_output(output: str) -> tuple[str, ...]:
    """Return non-empty, sanitized journal lines within the configured limit."""
    messages = [
        sanitize_journal_message(line.strip())
        for line in output.splitlines()
        if line.strip()
    ]
    return tuple(messages[-MAX_JOURNAL_LINES:])


def collect_failed_service_details(
    services: Iterable[ServiceInfo] | None = None,
) -> list[FailedServiceDetail]:
    """Collect diagnostics for failed services without changing system state.

    The service inventory and each diagnostic source are handled independently.
    A failure reading one source does not discard information from another.
    """
    service_records = list(collect_services() if services is None else services)
    failed_services = sorted(
        (service for service in service_records if service.is_failed),
        key=lambda service: service.name,
    )

    details: list[FailedServiceDetail] = []

    for service in failed_services:
        errors: list[str] = []
        properties: dict[str, str | None] = {}
        journal_messages: tuple[str, ...] = ()

        try:
            properties = parse_systemctl_properties(
                run_systemctl_show(service.name)
            )
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            errors.append(f"systemctl show: {error}")

        try:
            journal_messages = parse_journal_output(
                run_journal_for_service(service.name)
            )
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            errors.append(f"journalctl: {error}")

        details.append(
            FailedServiceDetail(
                name=service.name,
                result=properties.get("Result"),
                exec_main_code=properties.get("ExecMainCode"),
                exec_main_status=properties.get("ExecMainStatus"),
                fragment_path=properties.get("FragmentPath"),
                active_enter_timestamp=properties.get("ActiveEnterTimestamp"),
                unit_file_state=properties.get("UnitFileState"),
                journal_messages=journal_messages,
                collection_errors=tuple(errors),
            )
        )

    return details
