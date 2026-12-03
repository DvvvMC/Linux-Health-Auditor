"""PyInstaller entry point for the Linux Health Auditor CLI."""

from src.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
