"""Dark Professional Qt stylesheet."""

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #111827;
    color: #E5E7EB;
    font-family: "Noto Sans", "DejaVu Sans", sans-serif;
    font-size: 10pt;
}
QWidget#sidebar {
    background-color: #0B1220;
    border-right: 1px solid #263244;
}
QLabel#appTitle {
    color: #F9FAFB;
    font-size: 16pt;
    font-weight: 700;
}
QLabel#mutedText {
    color: #9CA3AF;
}
QPushButton#navButton {
    background-color: transparent;
    color: #CBD5E1;
    border: 0;
    border-radius: 7px;
    padding: 10px 12px;
    text-align: left;
}
QPushButton#navButton:hover {
    background-color: #1F2937;
    color: #FFFFFF;
}
QPushButton#navButton:checked {
    background-color: #243B5A;
    color: #FFFFFF;
    font-weight: 600;
}
QFrame#contentCard {
    background-color: #182334;
    border: 1px solid #2B3A4F;
    border-radius: 10px;
}
QLabel#cardTitle {
    color: #9CA3AF;
    font-size: 9pt;
}
QLabel#cardValue {
    color: #F9FAFB;
    font-size: 19pt;
    font-weight: 700;
}
QPushButton#primaryButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 0;
    border-radius: 7px;
    padding: 10px 16px;
    font-weight: 600;
}
QPushButton#primaryButton:hover {
    background-color: #1D4ED8;
}
QStatusBar {
    background-color: #0B1220;
    color: #9CA3AF;
    border-top: 1px solid #263244;
}
QStackedWidget {
    background-color: #111827;
}
"""
