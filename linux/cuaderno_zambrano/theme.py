from __future__ import annotations

LIGHT_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #F4F6F9;
    color: #1A1C1E;
    font-family: "Inter", "Noto Sans", "Segoe UI", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #1A1C1E;
}

#NavRail {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
}

#NavBrandTitle {
    color: #1565C0;
    font-size: 15px;
    font-weight: 800;
}

#NavBrandSub {
    color: #64748B;
    font-size: 11px;
}

QPushButton.navButton {
    text-align: left;
    padding: 11px 14px;
    border-radius: 10px;
    border: none;
    background-color: transparent;
    color: #475569;
    font-weight: 600;
    font-size: 13px;
}

QPushButton.navButton:hover {
    background-color: #EFF6FF;
    color: #1565C0;
}

QPushButton.navButton[active="true"] {
    background-color: #DBEAFE;
    color: #0D47A1;
    font-weight: 700;
}

#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
}

#TopTitle {
    color: #1565C0;
    font-size: 18px;
    font-weight: 800;
}

#DocenteBadge {
    background-color: #E3F2FD;
    color: #0D47A1;
    border-radius: 14px;
    padding: 5px 12px;
    font-weight: 700;
    font-size: 12px;
}

QFrame.card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}

QFrame.cardNote {
    background-color: #FFFDE7;
    border: 1px solid #FBC02D;
    border-radius: 14px;
}

QFrame.cardBackup {
    background-color: #E0F2F1;
    border: 1px solid #00897B;
    border-radius: 14px;
}

QFrame.cardInfo {
    background-color: #E3F2FD;
    border: 1px solid #90CAF9;
    border-radius: 14px;
}

QFrame.cardCompleted {
    background-color: #F1F8E9;
    border: 1px solid #81C784;
    border-radius: 14px;
}

QPushButton {
    background-color: #E2E8F0;
    color: #1E293B;
    border: none;
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #CBD5E1;
}

QPushButton:disabled {
    background-color: #E2E8F0;
    color: #94A3B8;
}

QPushButton.primaryBtn {
    background-color: #1565C0;
    color: #FFFFFF;
}

QPushButton.primaryBtn:hover {
    background-color: #0D47A1;
}

QPushButton.tealBtn {
    background-color: #00897B;
    color: #FFFFFF;
}

QPushButton.tealBtn:hover {
    background-color: #00695C;
}

QPushButton.amberBtn {
    background-color: #F57F17;
    color: #FFFFFF;
}

QPushButton.amberBtn:hover {
    background-color: #E65100;
}

QPushButton.whatsappBtn {
    background-color: #25D366;
    color: #FFFFFF;
}

QPushButton.whatsappBtn:hover {
    background-color: #1EBE5A;
}

QPushButton.dangerBtn {
    background-color: #FFEBEE;
    color: #C62828;
    border: 1px solid #EF9A9A;
}

QPushButton.dangerBtn:hover {
    background-color: #FFCDD2;
}

QPushButton.outlinedBtn {
    background-color: #FFFFFF;
    color: #1565C0;
    border: 1px solid #90CAF9;
}

QPushButton.outlinedBtn:hover {
    background-color: #EFF6FF;
}

QPushButton.chipBtn {
    background-color: #FFFFFF;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 14px;
    padding: 5px 12px;
}

QPushButton.chipBtn[selected="true"] {
    background-color: #1565C0;
    color: #FFFFFF;
    border: 1px solid #1565C0;
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QTimeEdit {
    background-color: #FFFFFF;
    color: #1A1C1E;
    border: 1.5px solid #94A3B8;
    border-radius: 8px;
    padding: 6px 10px;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    background-color: #FFFFFF;
    border: 2px solid #1565C0;
}

QTabWidget::pane {
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    background-color: #FFFFFF;
}

QTabBar::tab {
    background-color: #F1F5F9;
    color: #475569;
    padding: 8px 18px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #1565C0;
    color: #FFFFFF;
}

QTableWidget {
    background-color: #FFFFFF;
    gridline-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    selection-background-color: #DBEAFE;
    selection-color: #0D47A1;
}

QHeaderView::section {
    background-color: #1E293B;
    color: #FFFFFF;
    padding: 6px 8px;
    border: 1px solid #334155;
    font-weight: 700;
    font-size: 12px;
}

QScrollArea {
    border: none;
    background-color: transparent;
}
"""

DARK_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #111315;
    color: #E2E8F0;
    font-family: "Inter", "Noto Sans", "Segoe UI", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #E2E8F0;
}

#NavRail {
    background-color: #1E2124;
    border-right: 1px solid #2D3238;
}

#NavBrandTitle {
    color: #90CAF9;
    font-size: 15px;
    font-weight: 800;
}

#NavBrandSub {
    color: #94A3B8;
    font-size: 11px;
}

QPushButton.navButton {
    text-align: left;
    padding: 11px 14px;
    border-radius: 10px;
    border: none;
    background-color: transparent;
    color: #CBD5E1;
    font-weight: 600;
    font-size: 13px;
}

QPushButton.navButton:hover {
    background-color: #2A313C;
    color: #90CAF9;
}

QPushButton.navButton[active="true"] {
    background-color: #1E3A5F;
    color: #90CAF9;
    font-weight: 700;
}

#TopBar {
    background-color: #1E2124;
    border-bottom: 1px solid #2D3238;
}

#TopTitle {
    color: #90CAF9;
    font-size: 18px;
    font-weight: 800;
}

#DocenteBadge {
    background-color: #1E3A5F;
    color: #90CAF9;
    border-radius: 14px;
    padding: 5px 12px;
    font-weight: 700;
    font-size: 12px;
}

QFrame.card {
    background-color: #1E2124;
    border: 1px solid #2D3238;
    border-radius: 14px;
}

QFrame.cardNote {
    background-color: #2E2B18;
    border: 1px solid #B7950B;
    border-radius: 14px;
}

QFrame.cardBackup {
    background-color: #123330;
    border: 1px solid #4DB6AC;
    border-radius: 14px;
}

QFrame.cardInfo {
    background-color: #172B42;
    border: 1px solid #1E88E5;
    border-radius: 14px;
}

QFrame.cardCompleted {
    background-color: #1A2E1E;
    border: 1px solid #43A047;
    border-radius: 14px;
}

QPushButton {
    background-color: #2D3238;
    color: #E2E8F0;
    border: none;
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #3A4149;
}

QPushButton.primaryBtn {
    background-color: #1E88E5;
    color: #FFFFFF;
}

QPushButton.primaryBtn:hover {
    background-color: #1565C0;
}

QPushButton.tealBtn {
    background-color: #00897B;
    color: #FFFFFF;
}

QPushButton.amberBtn {
    background-color: #F57F17;
    color: #FFFFFF;
}

QPushButton.whatsappBtn {
    background-color: #25D366;
    color: #FFFFFF;
}

QPushButton.dangerBtn {
    background-color: #3E1C1E;
    color: #FF8A80;
    border: 1px solid #C62828;
}

QPushButton.outlinedBtn {
    background-color: transparent;
    color: #90CAF9;
    border: 1px solid #1E88E5;
}

QPushButton.chipBtn {
    background-color: #25292E;
    color: #CBD5E1;
    border: 1px solid #3A4149;
    border-radius: 14px;
    padding: 5px 12px;
}

QPushButton.chipBtn[selected="true"] {
    background-color: #1E88E5;
    color: #FFFFFF;
    border: 1px solid #1E88E5;
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QTimeEdit {
    background-color: #16191D;
    color: #F1F5F9;
    border: 1.5px solid #475569;
    border-radius: 8px;
    padding: 6px 10px;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    background-color: #16191D;
    border: 2px solid #42A5F5;
}

QTabWidget::pane {
    border: 1px solid #2D3238;
    border-radius: 10px;
    background-color: #1E2124;
}

QTabBar::tab {
    background-color: #25292E;
    color: #94A3B8;
    padding: 8px 18px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #1E88E5;
    color: #FFFFFF;
}

QTableWidget {
    background-color: #1E2124;
    gridline-color: #2D3238;
    border: 1px solid #3A4149;
    border-radius: 8px;
    color: #E2E8F0;
}

QHeaderView::section {
    background-color: #0F172A;
    color: #F8FAFC;
    padding: 6px 8px;
    border: 1px solid #334155;
    font-weight: 700;
    font-size: 12px;
}

QScrollArea {
    border: none;
    background-color: transparent;
}
"""
