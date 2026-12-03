# Linux Health Auditor

A read-only Linux system health auditing tool built with Python, featuring both a command-line interface (CLI) and a graphical user interface (GUI).

## Project Overview

Linux Health Auditor collects selected system information, checks common
health indicators, and produces a human-readable Markdown report.

The project is developed incrementally, with an emphasis on safe system
inspection, clear error handling, modular design, and testability.

The desktop interface follows a **Dark Professional** design direction.
The CLI remains a first-class interface; the GUI complements it rather than
replacing it.

## Features

- [x] Project foundation and development environment
- [x] System information audit
- [x] Disk capacity and block-device/partition inventory
- [x] Service status audit
- [x] User and sudo configuration audit
- [x] Network inventory and listening-socket audit
- [x] Login history audit implementation and unit-test file
- [x] Failed systemd services analysis implementation and unit-test file
- [x] Shared Markdown report engine implementation and unit-test file
- [x] CLI argument parsing and audit orchestration implementation
- [x] Per-section error isolation and partial-failure exit status
- [x] Explicit Markdown report output path
- [x] Initial PySide6 application window, sidebar, and navigation
- [x] Dark Professional stylesheet and dashboard placeholder
- [x] Background audit worker using QThread and shared Core orchestration
- [x] Dashboard Run Audit action, status, and summary
- [x] Audit-specific GUI views for all audit domains
- [x] Shared Markdown report preview and explicit export
- [ ] CLI/GUI final validation, Linux Mint testing, and release preparation

## Architecture

The application uses a shared Python core with two independent interfaces:

```text
                    Linux Health Auditor
                             |
                    Shared Python Core
             (collection, parsing, analysis, reports)
                       /           \
                      /             \
               CLI Interface     GUI Interface
                                (PySide6)
```

The core contains the auditing logic and must not depend on either interface.
The CLI and GUI call the same core functions so that results and safety
behavior remain consistent.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the architecture,
design principles, and implementation roadmap.

## CLI Usage

Run commands from the repository root:

```bash
# Run every available audit (also the default when no section is selected)
python3 src/main.py

# Run selected sections
python3 src/main.py --system --disk --network

# Run all audits explicitly
python3 src/main.py --all

# Write a Markdown report to an explicitly selected path
python3 src/main.py --all --output reports/health-report.md

# Show available options
python3 src/main.py --help
```

Available audit options:

| Option | Audit |
|---|---|
| `--system` | Operating system, CPU, and memory |
| `--disk` | Filesystems and block devices |
| `--services` | systemd service inventory |
| `--users` | Local accounts and sudo configuration |
| `--network` | Interfaces, addresses, routes, DNS, and listening sockets |
| `--login-history` | Successful and failed login history |
| `--failed-services` | Diagnostics for failed systemd services |
| `--all` | Every available audit |
| `--output FILE` | Write the Markdown report to FILE instead of standard output |

If no audit section is specified, all available audits run. A failure in one
section does not prevent other selected sections from running. Exit status
`0` means all selected collection steps completed, `1` indicates a partial
or output failure, and `2` indicates invalid command-line arguments.

## GUI Usage

Install the GUI dependency in your active virtual environment:

```bash
python3 -m pip install -r requirements.txt
```

Launch the graphical interface from the repository root:

```bash
python3 -m src.gui.app
```

The GUI provides a Dark Professional main window, sidebar navigation, and
separate result views for System, Disk, Services, Users, Network, and Login
History. The Dashboard runs the shared read-only audit orchestration in a
QThread. Result pages use the shared Markdown report engine, and the Reports
page previews the generated Markdown source and can export it after the user
chooses a destination.

## Technology Stack

- Python 3.12+
- Linux
- Python standard library for the audit core wherever practical
- PySide6 for the graphical interface
- Git and GitHub

The CLI and audit modules remain independent of PySide6. Only the GUI requires
the third-party Qt binding.

## Security Philosophy

The initial version is strictly read-only with respect to the audited host.

The tool is designed to inspect and report. It must not modify system
configurations, users, permissions, packages, or running services.

Writing a report is permitted only when the user explicitly supplies
`--output FILE`. The output file is a generated report, not a system
configuration change.

Collected reports may contain sensitive system information. Review reports
before sharing them. Generated reports are excluded from version control by
`.gitignore`.

## Project Structure

```text
Linux-Health-Auditor/
├── src/
│   ├── gui/
│   │   ├── app.py
│   │   ├── dashboard.py
│   │   ├── main_window.py
│   │   └── styles.py
│   ├── audit modules
│   ├── cli.py
│   └── main.py
├── tests/
├── docs/
│   └── ARCHITECTURE.md
├── reports/
├── README.md
├── requirements.txt
└── .gitignore
```

## Development

Create and activate a virtual environment on Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python --version
```

Run the unit tests during the final validation phase:

```bash
python3 -m unittest discover -s tests -v
```

Run the CLI help:

```bash
python3 src/main.py --help
```

## Project Status

The audit modules, shared Markdown report engine, and initial CLI integration
are present in the repository with corresponding unit-test files. The initial
PySide6 window and navigation structure are now in place. The test suite and
end-to-end execution are intentionally deferred until the planned final
validation phase on the target Linux Mint system.

The next phase is final automated validation, Linux Mint end-to-end testing, and release preparation.
