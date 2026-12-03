"""Unit tests for the shared Markdown report engine."""

import unittest
from datetime import datetime, timezone

from src.report_engine import (
    AuditReportData,
    build_markdown_report,
)
from src.system_info import SystemInfo
from src.disk_audit import DiskInfo, BlockDevice
from src.service_audit import ServiceInfo
from src.network_audit import (
    DnsServer,
    IPAddressInfo,
    ListeningSocket,
    NetworkAuditResult,
    NetworkInterface,
    RouteInfo,
)
from src.login_audit import LoginEvent, LoginHistoryResult
from src.failed_service_audit import FailedServiceDetail


class ReportEngineTests(unittest.TestCase):
    def setUp(self):
        self.timestamp = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)

    def test_empty_report_has_title_timestamp_and_read_only_notice(self):
        report = build_markdown_report(AuditReportData(), self.timestamp)
        self.assertIn("# Linux Health Auditor Report", report)
        self.assertIn("2026-12-03T12:00:00+00:00", report)
        self.assertIn("READ-ONLY", report)
        self.assertTrue(report.endswith("\n"))

    def test_renders_system_information(self):
        info = SystemInfo(
            hostname="test-host",
            os_name="Linux Mint",
            os_version="22.3",
            os_id="linuxmint",
            kernel_release="6.8.0",
            architecture="x86_64",
            cpu_model="Example CPU",
            logical_cpus=4,
            physical_cores=2,
            memory_total_kib=8 * 1024 * 1024,
            memory_available_kib=4 * 1024 * 1024,
        )
        report = build_markdown_report(
            AuditReportData(system_info=info), self.timestamp
        )
        self.assertIn("## System information", report)
        self.assertIn("test-host", report)
        self.assertIn("Example CPU", report)
        self.assertIn("8,388,608 KiB", report)

    def test_renders_disk_and_block_device_sections(self):
        filesystem = DiskInfo(
            device="/dev/sda1",
            filesystem="ext4",
            total_bytes=10 * 1024**3,
            used_bytes=4 * 1024**3,
            available_bytes=6 * 1024**3,
            usage_percent=40,
            mountpoint="/",
        )
        device = BlockDevice(
            name="sda1",
            path="/dev/sda1",
            device_type="part",
            size_bytes=10 * 1024**3,
            read_only=False,
            transport="sata",
            filesystem="ext4",
            uuid="uuid-value",
            mountpoints=["/"],
            parent_path="/dev/sda",
        )
        report = build_markdown_report(
            AuditReportData(filesystems=[filesystem], block_devices=[device]),
            self.timestamp,
        )
        self.assertIn("## Filesystem capacity", report)
        self.assertIn("40%", report)
        self.assertIn("## Block devices", report)
        self.assertIn("/dev/sda", report)

    def test_renders_service_state(self):
        service = ServiceInfo(
            name="cron.service",
            description="Cron daemon",
            load_state="loaded",
            active_state="active",
            sub_state="running",
            unit_file_state="enabled",
            unit_file_preset="enabled",
            fragment_path="/usr/lib/systemd/system/cron.service",
        )
        report = build_markdown_report(
            AuditReportData(services=[service]), self.timestamp
        )
        self.assertIn("cron.service", report)
        self.assertIn("running", report)

    def test_renders_users_without_gecos_or_home(self):
        from src.user_audit import (
            GroupInfo, UserInfo, SudoersFileInfo, UserAuditResult
        )
        user = UserInfo(
            username="alice",
            uid=1000,
            primary_gid=1000,
            gecos="Alice Private Person",
            home="/home/alice-private",
            shell="/bin/bash",
            primary_group="alice",
            supplementary_groups=("sudo",),
        )
        audit = UserAuditResult(
            users=(user,),
            groups=(GroupInfo("sudo", 27, ("alice",)),),
            sudoers_files=(
                SudoersFileInfo(
                    "/etc/sudoers", True, True, 0, "0440", True, (), None
                ),
            ),
            unknown_sudo_members=(),
        )
        report = build_markdown_report(
            AuditReportData(user_audit=audit), self.timestamp
        )
        self.assertIn("alice", report)
        self.assertIn("NOPASSWD indicator", report)
        self.assertNotIn("Alice Private Person", report)
        self.assertNotIn("/home/alice-private", report)

    def test_renders_network_sections(self):
        network = NetworkAuditResult(
            interfaces=(
                NetworkInterface(
                    "eth0", 2, 1500, "UP", "00:11:22:33:44:55", ("UP",),
                    (IPAddressInfo("inet", "192.0.2.10", 24, "global"),),
                ),
            ),
            routes=(RouteInfo("default", "192.0.2.1", "eth0", "static", "global", 100, "main"),),
            dns_servers=(DnsServer("192.0.2.53"),),
            listening_sockets=(ListeningSocket("tcp", "0.0.0.0", 22, "LISTEN"),),
        )
        report = build_markdown_report(
            AuditReportData(network_audit=network), self.timestamp
        )
        self.assertIn("192.0.2.10/24", report)
        self.assertIn("192.0.2.1", report)
        self.assertIn("192.0.2.53", report)
        self.assertIn("0.0.0.0", report)

    def test_renders_login_events_and_collection_errors(self):
        event = LoginEvent(
            username="alice",
            terminal="pts/0",
            remote_host="192.0.2.20",
            started_at=datetime(2026, 12, 1, 9, 0),
            ended_at=None,
            status="logged_in",
            duration=None,
            source="successful",
        )
        result = LoginHistoryResult((event,), (), None, "Permission denied")
        report = build_markdown_report(
            AuditReportData(login_history=result), self.timestamp
        )
        self.assertIn("Successful session history", report)
        self.assertIn("192.0.2.20", report)
        self.assertIn("Permission denied", report)

    def test_renders_failed_service_diagnostics(self):
        detail = FailedServiceDetail(
            name="broken.service",
            result="exit-code",
            exec_main_code="exited",
            exec_main_status="1",
            fragment_path="/etc/systemd/system/broken.service",
            active_enter_timestamp="Thu 2026-12-03 10:00:00 UTC",
            unit_file_state="enabled",
            journal_messages=("startup failed",),
            collection_errors=("journal access denied",),
        )
        report = build_markdown_report(
            AuditReportData(failed_services=[detail]), self.timestamp
        )
        self.assertIn("broken.service", report)
        self.assertIn("exit-code", report)
        self.assertIn("startup failed", report)
        self.assertIn("journal access denied", report)

    def test_escapes_markdown_table_pipes_and_newlines(self):
        service = ServiceInfo(
            name="bad|service.service",
            description="line one\nline two",
            load_state="loaded",
            active_state="failed",
            sub_state="failed",
            unit_file_state="enabled",
            unit_file_preset=None,
            fragment_path=None,
        )
        report = build_markdown_report(
            AuditReportData(services=[service]), self.timestamp
        )
        self.assertIn(r"bad\|service.service", report)
        self.assertIn("line one line two", report)

    def test_collection_notes_are_included_and_escaped(self):
        report = build_markdown_report(
            AuditReportData(collection_notes=("network | unavailable",)),
            self.timestamp,
        )
        self.assertIn(r"network \| unavailable", report)
        self.assertIn("## Collection notes", report)

    def test_none_sections_are_omitted_but_empty_collections_are_reported(self):
        report = build_markdown_report(
            AuditReportData(services=[]), self.timestamp
        )
        self.assertNotIn("## System information", report)
        self.assertIn("## Systemd services", report)
        self.assertIn("No records found.", report)


if __name__ == "__main__":
    unittest.main()
