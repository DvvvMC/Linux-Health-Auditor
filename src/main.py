"""Application entry point for Linux Health Auditor."""

try:
    from .cli import main
except ImportError:  # Support: python3 src/main.py
    from cli import main


if __name__ == "__main__":
    raise SystemExit(main())
