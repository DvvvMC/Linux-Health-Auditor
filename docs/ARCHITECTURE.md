# Linux Health Auditor — Architecture

## 1. Product Direction

Linux Health Auditor is a read-only Linux system auditing application.

The final product provides two interfaces:

- **CLI:** a practical command-line interface for terminal workflows,
  automation-friendly execution, and troubleshooting.
- **GUI:** a desktop interface using **PySide6**, following a
  **Dark Professional** visual direction.

Both interfaces use the same Python core. The GUI is a presentation layer,
not a separate implementation of the auditing logic.

## 2. High-Level Architecture

```text
                    Linux Health Auditor
                             |
                 Application / Interface Layer
                       /           \
                      /             \
               CLI Interface     GUI Interface
                                  PySide6
                       \           /
                        \         /
                     Shared Python Core
              /             |              \
       Collectors         Analysis       Report Engine
              |
       Linux system sources
       (/proc, /etc, df, lsblk,
        systemd tools, etc.)
```

### Layer responsibilities

| Layer | Responsibility |
|---|---|
| CLI | Parse arguments, orchestrate selected audits, display or save reports |
| GUI | Present dashboards, audit results, status, and report actions |
| Core collectors | Gather system data using read-only operations |
| Parsers | Convert command output and system files into structured data |
| Analysis | Derive transparent health indicators from collected facts |
| Report engine | Produce Markdown reports from core audit results |

The core must not import GUI or CLI modules. Interface modules may import
core modules; the reverse dependency is not allowed.

## 3. Design Rules

1. **Read-only by default:** no configuration changes, file deletion,
   permission changes, package installation, user changes, or service
   restarts.
2. **One source of audit logic:** CLI and GUI call the same core functions.
3. **Structured data:** collectors return dataclasses or other explicit
   data structures rather than printing directly.
4. **Separation of concerns:** collection, parsing, analysis, presentation,
   and reporting remain distinct responsibilities.
5. **Safe subprocess use:** pass argument lists to `subprocess.run`;
   do not build shell command strings or use `shell=True`.
6. **Bounded execution:** external commands should use sensible timeouts and
   explicit error handling.
7. **Honest results:** distinguish unavailable data, permission errors,
   missing tools, and actual unhealthy states. Never silently invent values.
8. **Testability:** parsers and analysis functions should be testable with
   fixture data and mocked subprocess calls.
9. **Sensitive output:** generated reports may contain hostnames, usernames,
   addresses, UUIDs, and other system details. Keep generated reports out of
   Git commits by default.
10. **No duplicated business logic:** GUI widgets must not parse raw system
    command output independently from the core.

## 4. Current Source Layout

Audit modules currently live directly under `src/`. A move into dedicated
`core/`, `cli/`, and `gui/` packages is reserved for a deliberate
refactoring phase with tests updated alongside it.

```text
src/
├── gui/
│   ├── __init__.py
│   ├── app.py
│   ├── dashboard.py
│   ├── main_window.py
│   └── styles.py
├── system_info.py
├── disk_audit.py
├── service_audit.py
├── user_audit.py
├── network_audit.py
├── login_audit.py
├── failed_service_audit.py
├── report_engine.py
├── cli.py
└── main.py
```

## 5. CLI Architecture

The CLI uses Python's standard-library `argparse` module.

Supported selection options are:

- `--system`
- `--disk`
- `--services`
- `--users`
- `--network`
- `--login-history`
- `--failed-services`
- `--all`
- `--output FILE`

When no section is selected, all audits run by default. The CLI orchestrator
calls the same collectors that the GUI will use and places their structured
results into `AuditReportData`. The shared `build_markdown_report` function
creates the final Markdown content.

Each section is isolated from failures in other sections. Collection errors
are added to the report as collection notes. The CLI returns:

| Exit code | Meaning |
|---|---|
| 0 | All selected collection steps completed |
| 1 | Partial collection failure or report output failure |
| 2 | Invalid command-line arguments |

The report is printed to standard output by default. A report file is written
only when the user explicitly supplies `--output FILE`. This file output is
separate from inspection of the audited host and does not change system
configuration.

The failed-service audit reuses the service inventory when both are selected,
avoiding duplicate service collection.

## 6. GUI Foundation — Dark Professional

The initial GUI foundation is implemented with PySide6.

### Current implementation

- QApplication setup and Qt event loop entry point.
- Main QMainWindow with a minimum size and application title.
- Fixed-width sidebar with navigation buttons.
- QStackedWidget for switching between application pages.
- Initial Dashboard with System, CPU, Memory, and Storage metric placeholders.
- Dedicated result pages for System, Disk, Services, Users, Network, and Login History.
- Reports page with shared Markdown source preview and explicit file export.
- Shared Dark Professional stylesheet.
- Structural GUI unit tests designed for an offscreen Qt platform.
- An `AuditWorker` QObject moved to a dedicated `QThread`.
- Qt signals deliver completed structured results, Markdown report text, and errors.
- Dashboard Run Audit control, running state, and summary metrics.

Launch from the repository root with:

```bash
python3 -m src.gui.app
```

### Next GUI phases

- Final automated and Linux Mint end-to-end validation.

### Visual principles

- Dark neutral base with restrained accent colors.
- Strong contrast and readable typography.
- Consistent spacing and clear information hierarchy.
- Color must not be the only way to communicate severity or status.
- Avoid decorative charts that imply precision not present in the source data.

### GUI safety

The GUI is an inspection and reporting interface only. Buttons such as
“Run Audit” and “Export Report” may collect or export data, but must not make
system changes. Any future feature that could change the host is outside the
current project scope.

## 7. Technology Choices

- **Python 3.12+:** application language.
- **Python standard library:** preferred for core collection, parsing,
  subprocess handling, CLI, and tests.
- **PySide6:** GUI toolkit; required only to launch the graphical interface.
- **unittest:** current test framework.
- **Git/GitHub:** source control and project documentation.

The CLI and audit modules do not import PySide6 and remain usable without the
GUI dependency.

## 8. Implementation Roadmap

1. Project foundation and environment setup — complete.
2. System information audit — implementation present.
3. Disk audit — implementation and unit-test file present.
4. Service audit — implementation and unit-test file present.
5. User and sudo audit — implementation and unit-test file present.
6. Network inventory and listening-socket audit — implementation and unit-test file present.
7. Login history audit — implementation and unit-test file present.
8. Failed systemd services analysis — implementation and unit-test file present.
9. Shared Markdown report engine — implementation and unit-test file present.
10. CLI integration and stabilization — initial implementation and unit-test file present.
11. GUI foundation and main window — initial implementation and unit-test file present.
12. Background workers and shared-Core integration — initial implementation present.
13. Audit-specific views, dashboard data, and report preview/export — initial implementation present.
14. Final automated and Linux Mint validation, documentation, packaging, and first release.

## 9. Audit Module Notes

The system information collector reads operating-system metadata and
information from `/proc`. Disk inventory uses `df` and `lsblk`.
Service inventory uses systemd query commands. User auditing reads local
account/group and sudoers metadata. Network auditing inventories interfaces,
IPv4/IPv6 addresses, routes, DNS nameservers, and listening TCP/UDP sockets.
It does not inspect firewall rules or modify network configuration.

The login-history collector reads successful session records through `last`
and failed authentication records through `lastb`. These sources are queried
independently: a permission failure reading `btmp` is reported without
discarding successfully collected `wtmp` history. Reboot and shutdown records
are treated as system events rather than ordinary user logins. `lastlog`
inventory remains outside the first implementation scope.

The failed-service analysis selects only units whose runtime active state is
`failed`. For each selected service it reads a fixed set of systemd properties
and at most 20 recent journal lines. Journal messages are length-bounded and
common inline secret assignments are redacted; this is a precaution, not a
guarantee that every sensitive value can be detected. Property and journal
collection errors are recorded independently.

## 10. Shared Markdown Report Engine

The report engine accepts an `AuditReportData` object containing optional
structured results from completed collectors. It formats only supplied data
into Markdown and performs no system collection, subprocess execution, or
file writing. Missing sections are omitted; supplied but empty collections
are explicitly shown as empty.

Both CLI and GUI call the same `build_markdown_report` function. The report
warns that it may contain sensitive system details. Account GECOS and
home-directory fields are intentionally omitted, but network addresses,
usernames, login records, device identifiers, and service diagnostics may
still be sensitive. Review reports before sharing.

## 11. Background GUI Execution

The GUI runs the same `run_selected_audits` orchestration used by the CLI.
`AuditWorker` executes the collection and shared Markdown rendering inside a
`QThread`; it does not duplicate collector logic. The worker communicates with
the GUI through Qt signals. Widgets are updated only by slots on the GUI thread.
The Run Audit button is disabled while collection is active. The worker emits
completion, failure, and finished signals so the thread can shut down cleanly.

## 12. Audit Result Views and Report Export

Each audit domain has a dedicated read-only page. The pages do not parse raw
command output or duplicate collection logic; they create a section-specific
`AuditReportData` object and call the shared Markdown report renderer. This
keeps formatting consistent with the CLI and honors the report engine's
privacy exclusions, including omission of account GECOS and home-directory
fields.

The Reports page previews the generated Markdown source in a read-only text
view. Export is performed only after the user explicitly chooses a destination
through a save-file dialog. The GUI does not silently write reports to disk.

## 13. Validation Status

Implementation files and unit-test files have been added incrementally, but
their presence does not mean the complete test suite has passed. As agreed,
automated and end-to-end validation on the target Linux Mint system is
deferred until the Core, report engine, CLI, and GUI are complete.
