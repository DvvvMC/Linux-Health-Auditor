"""Shared Markdown report generation for Linux Health Auditor.

This module formats already-collected audit results. It does not collect data,
execute commands, write files, or depend on CLI/GUI frameworks.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Sequence

try:
    from .system_info import SystemInfo
    from .disk_audit import DiskInfo, BlockDevice
    from .service_audit import ServiceInfo
    from .user_audit import UserAuditResult
    from .network_audit import NetworkAuditResult
    from .login_audit import LoginHistoryResult
    from .failed_service_audit import FailedServiceDetail
except ImportError:  # Support direct imports when src/ is on sys.path.
    from system_info import SystemInfo
    from disk_audit import DiskInfo, BlockDevice
    from service_audit import ServiceInfo
    from user_audit import UserAuditResult
    from network_audit import NetworkAuditResult
    from login_audit import LoginHistoryResult
    from failed_service_audit import FailedServiceDetail


@dataclass(frozen=True)
class AuditReportData:
    """Optional structured results supplied by the audit orchestration layer."""

    system_info: SystemInfo | None = None
    filesystems: Sequence[DiskInfo] | None = None
    block_devices: Sequence[BlockDevice] | None = None
    services: Sequence[ServiceInfo] | None = None
    user_audit: UserAuditResult | None = None
    network_audit: NetworkAuditResult | None = None
    login_history: LoginHistoryResult | None = None
    failed_services: Sequence[FailedServiceDetail] | None = None
    collection_notes: Sequence[str] = ()


def _cell(value: object | None) -> str:
    """Make a single-line, pipe-safe Markdown table cell."""
    if value is None:
        text = "Not reported"
    else:
        text = str(value)
    return (
        text.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def _table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    """Render a Markdown table with escaped cells."""
    header_line = "| " + " | ".join(_cell(item) for item in headers) + " |"
    separator = "| " + " | ".join("---" for _ in headers) + " |"
    if not rows:
        return "No records found."
    body = [
        "| " + " | ".join(_cell(value) for value in row) + " |"
        for row in rows
    ]
    return "\n".join([header_line, separator, *body])


def _gib(value: int) -> str:
    return f"{value / (1024 ** 3):.2f} GiB"


def _format_timestamp(value: datetime | None) -> str:
    return value.isoformat(sep=" ", timespec="seconds") if value else "Not reported"


def _render_system(info: SystemInfo) -> str:
    rows = [
        ("Hostname", info.hostname),
        ("Distribution", f"{info.os_name} {info.os_version}".strip()),
        ("Distribution ID", info.os_id),
        ("Kernel", info.kernel_release),
        ("Architecture", info.architecture),
        ("CPU model", info.cpu_model),
        ("Logical CPUs", info.logical_cpus),
        ("Physical cores", info.physical_cores),
        ("Memory total", f"{info.memory_total_kib:,} KiB ({info.memory_total_kib / (1024 ** 2):.2f} GiB)"),
        ("Memory available", f"{info.memory_available_kib:,} KiB ({info.memory_available_kib / (1024 ** 2):.2f} GiB)"),
    ]
    return _table(("Property", "Value"), rows)


def _render_filesystems(filesystems: Sequence[DiskInfo]) -> str:
    rows = [
        (
            item.device,
            item.filesystem,
            _gib(item.total_bytes),
            _gib(item.used_bytes),
            _gib(item.available_bytes),
            f"{item.usage_percent}%" if item.usage_percent is not None else "Not reported",
            item.mountpoint,
        )
        for item in filesystems
    ]
    return _table(
        ("Device", "Filesystem", "Total", "Used", "Available", "Usage", "Mount"),
        rows,
    )


def _render_block_devices(devices: Sequence[BlockDevice]) -> str:
    rows = [
        (
            item.path,
            item.device_type,
            _gib(item.size_bytes),
            "Yes" if item.read_only else "No",
            item.parent_path or "None",
            ", ".join(item.mountpoints) or "None",
        )
        for item in devices
    ]
    return _table(
        ("Path", "Type", "Size", "Read-only", "Parent", "Mount points"),
        rows,
    )


def _render_services(services: Sequence[ServiceInfo]) -> str:
    rows = [
        (
            item.name,
            item.active_state,
            item.sub_state,
            item.unit_file_state,
            item.load_state,
        )
        for item in services
    ]
    return _table(
        ("Service", "Active", "Sub-state", "Unit-file state", "Load"),
        rows,
    )


def _render_users(result: UserAuditResult) -> str:
    sections = [
        "### Local accounts",
        _table(
            ("Username", "UID", "Primary GID", "Primary group", "Shell", "UID 0"),
            [
                (
                    user.username,
                    user.uid,
                    user.primary_gid,
                    user.primary_group,
                    user.shell,
                    "Yes" if user.is_uid_zero else "No",
                )
                for user in result.users
            ],
        ),
        "### Sudo group members",
        _table(
            ("Username", "UID"),
            [(user.username, user.uid) for user in result.sudo_group_members],
        ),
        "### Sudoers file indicators",
        _table(
            ("Path", "Exists", "Readable", "Owner UID", "Mode", "NOPASSWD indicator", "Read status"),
            [
                (
                    item.path,
                    "Yes" if item.exists else "No",
                    "Yes" if item.readable else "No",
                    item.owner_uid,
                    item.mode,
                    (
                        "Unknown" if item.contains_nopasswd is None
                        else "Yes" if item.contains_nopasswd else "No"
                    ),
                    item.read_error or "OK",
                )
                for item in result.sudoers_files
            ],
        ),
        "Unknown sudo-group members: "
        + (_cell(", ".join(result.unknown_sudo_members)) if result.unknown_sudo_members else "None"),
    ]
    return "\n\n".join(sections)


def _render_network(result: NetworkAuditResult) -> str:
    sections = [
        "### Interfaces and addresses",
        _table(
            ("Interface", "State", "MTU", "MAC", "Addresses"),
            [
                (
                    interface.name,
                    interface.state,
                    interface.mtu,
                    interface.mac_address,
                    ", ".join(
                        f"{address.address}/{address.prefix_length}"
                        for address in interface.addresses
                    ) or "None",
                )
                for interface in result.interfaces
            ],
        ),
        "### Routes",
        _table(
            ("Destination", "Gateway", "Interface", "Protocol", "Metric", "Table"),
            [
                (
                    route.destination,
                    route.gateway,
                    route.interface,
                    route.protocol,
                    route.metric,
                    route.table,
                )
                for route in result.routes
            ],
        ),
        "### DNS servers",
        _table(("Address",), [(server.address,) for server in result.dns_servers]),
        "### Listening sockets",
        _table(
            ("Protocol", "State", "Local address", "Port"),
            [
                (socket.protocol, socket.state, socket.local_address, socket.local_port)
                for socket in result.listening_sockets
            ],
        ),
    ]
    return "\n\n".join(sections)


def _render_login_history(result: LoginHistoryResult) -> str:
    def event_rows(events):
        return [
            (
                event.username,
                event.terminal,
                event.remote_host,
                _format_timestamp(event.started_at),
                _format_timestamp(event.ended_at),
                event.status,
                event.duration,
            )
            for event in events
        ]

    sections = [
        "### Successful session history",
        _table(
            ("Username", "Terminal", "Remote host", "Started", "Ended", "Status", "Duration"),
            event_rows(result.successful_logins),
        ),
        "Collection status: " + (_cell(result.successful_error) if result.successful_error else "OK"),
        "### Failed authentication history",
        _table(
            ("Username", "Terminal", "Remote host", "Started", "Ended", "Status", "Duration"),
            event_rows(result.failed_logins),
        ),
        "Collection status: " + (_cell(result.failed_error) if result.failed_error else "OK"),
    ]
    return "\n\n".join(sections)


def _render_failed_services(details: Sequence[FailedServiceDetail]) -> str:
    sections = [
        _table(
            ("Service", "Result", "Exec code", "Exec status", "Unit-file state", "Fragment path"),
            [
                (
                    item.name,
                    item.result,
                    item.exec_main_code,
                    item.exec_main_status,
                    item.unit_file_state,
                    item.fragment_path,
                )
                for item in details
            ],
        )
    ]

    for item in details:
        sections.append(f"#### { _cell(item.name) } — recent journal messages")
        if item.journal_messages:
            sections.extend(f"- {_cell(message)}" for message in item.journal_messages)
        else:
            sections.append("No journal messages available.")
        if item.collection_errors:
            sections.append(
                "Collection errors: " + _cell("; ".join(item.collection_errors))
            )
    return "\n\n".join(sections) if details else "No failed services found."


def build_markdown_report(
    data: AuditReportData,
    generated_at: datetime | None = None,
) -> str:
    """Build a Markdown report from supplied results without collecting data."""
    timestamp = generated_at or datetime.now().astimezone()
    sections = [
        "# Linux Health Auditor Report",
        f"**Generated:** {_cell(timestamp.isoformat(timespec='seconds'))}",
        "**Mode:** READ-ONLY",
        "",
        "> This report may contain sensitive system details. Review it before sharing.",
    ]

    renderers = (
        ("System information", data.system_info, _render_system),
        ("Filesystem capacity", data.filesystems, _render_filesystems),
        ("Block devices", data.block_devices, _render_block_devices),
        ("Systemd services", data.services, _render_services),
        ("Users and sudo configuration", data.user_audit, _render_users),
        ("Network audit", data.network_audit, _render_network),
        ("Login history", data.login_history, _render_login_history),
        ("Failed systemd services", data.failed_services, _render_failed_services),
    )

    for heading, value, renderer in renderers:
        if value is not None:
            sections.extend(["", f"## {heading}", "", renderer(value)])

    if data.collection_notes:
        sections.extend(["", "## Collection notes", ""])
        sections.extend(f"- {_cell(note)}" for note in data.collection_notes)

    sections.extend(["", "---", "Generated by Linux Health Auditor."])
    return "\n".join(sections).rstrip() + "\n"
