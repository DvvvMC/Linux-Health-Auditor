"""Read-only login history audit using util-linux last/lastb tools."""

from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import re
import subprocess


_DATE_PATTERN = (
    r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) "
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) "
    r"\s*\d{1,2} \d{2}:\d{2}:\d{2} \d{4}"
)
_DATE_RE = re.compile(rf"^({_DATE_PATTERN})(?:\s+|$)")
_DURATION_RE = re.compile(r"\(([^()]*)\)\s*$")


@dataclass(frozen=True)
class LoginEvent:
    """One parsed record from wtmp or btmp history."""

    username: str
    terminal: str
    remote_host: str | None
    started_at: datetime
    ended_at: datetime | None
    status: str
    duration: str | None
    source: str


@dataclass(frozen=True)
class LoginHistoryResult:
    """Successful and failed login records, with independent collection errors."""

    successful_logins: tuple[LoginEvent, ...]
    failed_logins: tuple[LoginEvent, ...]
    successful_error: str | None
    failed_error: str | None


def _run_history_command(command: list[str]) -> str:
    """Run a history utility with a fixed locale and bounded execution time."""
    environment = os.environ.copy()
    environment["LC_ALL"] = "C"

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
        env=environment,
    )
    return result.stdout


def run_last() -> str:
    """Read successful session history from wtmp."""
    return _run_history_command(["last", "-F", "-w", "-i"])


def run_lastb() -> str:
    """Read failed authentication history from btmp."""
    return _run_history_command(["lastb", "-F", "-w", "-i"])


def _parse_timestamp(value: str) -> datetime:
    """Parse the English full-date format forced by LC_ALL=C."""
    normalized = re.sub(r"\s+", " ", value.strip())
    try:
        return datetime.strptime(normalized, "%a %b %d %H:%M:%S %Y")
    except ValueError as error:
        raise ValueError(f"Invalid login-history timestamp: {value}") from error


def _extract_date(value: str) -> tuple[datetime, str]:
    """Parse a date at the start of value and return the remaining text."""
    match = _DATE_RE.match(value)
    if match is None:
        raise ValueError(f"Missing timestamp in login-history record: {value}")

    timestamp_text = match.group(1)
    remaining = value[match.end():].strip()
    return _parse_timestamp(timestamp_text), remaining


def parse_login_history(output: str, source: str = "successful") -> list[LoginEvent]:
    """Parse the standard wide, full-date output of last or lastb.

    Lines describing the beginning of a log, or empty lines, are ignored.
    Records with an unrecognized layout are rejected rather than silently
    misclassified. The source must be 'successful' or 'failed'.
    """
    if source not in {"successful", "failed"}:
        raise ValueError("source must be 'successful' or 'failed'")

    events: list[LoginEvent] = []

    for line_number, raw_line in enumerate(output.splitlines(), start=1):
        line = raw_line.rstrip()
        if not line.strip():
            continue

        if re.match(r"^(?:wtmp|btmp) begins\b", line):
            continue

        fields = line.split(None, 2)
        if len(fields) != 3:
            raise ValueError(f"Invalid login-history row on line {line_number}")

        username, terminal, remainder = fields

        # The host column is optional. If the remainder starts with a date,
        # no host was recorded; otherwise its first token is the host field.
        try:
            started_at, after_start = _extract_date(remainder)
            remote_host = None
        except ValueError:
            host_parts = remainder.split(None, 1)
            if len(host_parts) != 2:
                raise ValueError(
                    f"Invalid login-history row on line {line_number}"
                )
            remote_host = host_parts[0]
            started_at, after_start = _extract_date(host_parts[1])

        if not after_start.startswith("-"):
            raise ValueError(f"Missing end marker on line {line_number}")

        end_text = after_start[1:].strip()
        duration_match = _DURATION_RE.search(end_text)
        duration = duration_match.group(1) if duration_match else None
        if duration_match:
            end_text = end_text[:duration_match.start()].strip()

        if end_text == "still logged in":
            ended_at = None
            status = "logged_in"
        elif end_text == "still running":
            ended_at = None
            status = "running"
        elif end_text in {"down", "system down"}:
            ended_at = None
            status = "shutdown"
        elif end_text == "crash":
            ended_at = None
            status = "crashed"
        elif end_text:
            ended_at = _parse_timestamp(end_text)
            status = "ended"
        else:
            raise ValueError(f"Missing session end status on line {line_number}")

        if username == "reboot":
            status = "reboot"
        elif username == "shutdown":
            status = "shutdown"

        events.append(
            LoginEvent(
                username=username,
                terminal=terminal,
                remote_host=remote_host,
                started_at=started_at,
                ended_at=ended_at,
                status=status,
                duration=duration,
                source=source,
            )
        )

    return events


def _collect_history(command_runner, source: str) -> tuple[tuple[LoginEvent, ...], str | None]:
    """Collect one history source without preventing the other source."""
    try:
        output = command_runner()
        return tuple(parse_login_history(output, source=source)), None
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return (), str(error)


def collect_login_history() -> LoginHistoryResult:
    """Collect successful and failed login history independently."""
    successful, successful_error = _collect_history(run_last, "successful")
    failed, failed_error = _collect_history(run_lastb, "failed")

    return LoginHistoryResult(
        successful_logins=successful,
        failed_logins=failed,
        successful_error=successful_error,
        failed_error=failed_error,
    )
