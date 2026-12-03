# Linux Health Auditor

A read-only Linux system health auditing tool built with Python, featuring a command-line interface (CLI), a PySide6 graphical interface (GUI), and shared Markdown reporting.

## Features

- System information: OS, kernel, CPU, and memory
- Disk audit: filesystem capacity and block-device/partition inventory
- Service audit: systemd service states and unit-file information
- User audit: local accounts, groups, and sudo configuration indicators
- Network audit: interfaces, addresses, routes, DNS, and listening TCP/UDP sockets
- Login history: successful and failed login records
- Failed-service diagnostics: selected systemd properties and bounded recent journal messages
- Shared Markdown report engine used by both interfaces
- CLI with selectable audit sections, partial-failure reporting, and explicit report output
- Dark Professional PySide6 GUI with dashboard, audit result pages, background execution, and Markdown export
- Automated unit-test workflow through GitHub Actions

## Safety and privacy

Linux Health Auditor is designed to be **read-only with respect to the audited host**. It inspects system information and does not change system configuration, users, permissions, packages, or running services.

The application writes a report only when the user explicitly requests an output file or exports one through the GUI. Report files may contain sensitive details such as hostnames, usernames, IP addresses, device identifiers, login records, and service diagnostics. Review reports before sharing them. Generated reports are excluded from version control by default.

Some audit sources may require additional permissions. The tool does not automatically elevate privileges; unavailable information is reported as a collection warning where possible.

## Requirements

- Linux
- Python 3.12 or newer
- PySide6 6.7 or newer (GUI only)

The CLI and audit core use the Python standard library and do not require PySide6.

## Installation

Clone the repository and create a virtual environment:

```bash
git clone https://github.com/DvvvMC/Linux-Health-Auditor.git
cd Linux-Health-Auditor

python3 -m venv .venv
source .venv/bin/activate
```

Install the GUI dependency:

```bash
python3 -m pip install -r requirements.txt
```

If you only need the CLI, you can skip installing the requirements.

## CLI usage

Run commands from the repository root:

```bash
# Show available options
python3 -m src.cli --help

# Run all available audits
python3 -m src.cli --all

# Run selected sections
python3 -m src.cli --system --disk --network

# Save a Markdown report to an explicitly chosen path
python3 -m src.cli --all --output reports/health-report.md
```

Available options:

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
| `--output FILE` | Write the Markdown report to FILE |

When no audit section is specified, all available audits run by default. A failure in one section does not prevent independent sections from running.

Exit codes:

- `0`: all selected collection steps completed
- `1`: partial collection failure or report output failure
- `2`: invalid command-line arguments

## GUI usage

Launch the graphical application from the repository root:

```bash
python3 -m src.gui.app
```

The GUI includes a dashboard and dedicated pages for System, Disk, Services, Users, Network, and Login History. Audits run in a background Qt thread so the interface remains responsive. The Reports page previews the generated Markdown and supports explicit export to a user-selected location.

## Tests

Run the test suite from the repository root:

```bash
python3 -m compileall -q src tests
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v
```

The project was validated on Linux Mint 22.3 with Python 3.12.3. The final local validation completed successfully: **144 unit tests passed**, compilation completed without errors, and both CLI and GUI workflows were manually exercised, including audit execution, result views, and Markdown export.

GitHub Actions is configured to run compilation and the unit-test suite on pushes and pull requests targeting `main`. A successful local test run does not imply that a GitHub Actions run has also completed.

## Architecture

Both interfaces use the same Python audit modules and report engine:

```text
                    Linux Health Auditor
                             |
                       Shared Core
                (collectors, parsers, reports)
                       /           \\
                      /             \\
               CLI Interface     GUI Interface
                                (PySide6)
```

The core is independent of the GUI. The GUI does not duplicate system collection or parsing logic.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for implementation details and design principles.

## Project structure

```text
Linux-Health-Auditor/
├── .github/
│   └── workflows/
│       └── tests.yml
├── docs/
│   └── ARCHITECTURE.md
├── src/
│   ├── gui/
│   │   ├── app.py
│   │   ├── audit_views.py
│   │   ├── dashboard.py
│   │   ├── main_window.py
│   │   ├── styles.py
│   │   └── workers.py
│   ├── system_info.py
│   ├── disk_audit.py
│   ├── service_audit.py
│   ├── user_audit.py
│   ├── network_audit.py
│   ├── login_audit.py
│   ├── failed_service_audit.py
│   ├── report_engine.py
│   ├── cli.py
│   └── main.py
├── tests/
├── README.md
├── LICENSE
├── requirements.txt
└── .gitignore
```

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
