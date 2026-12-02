"""Windows 11 Fluent Dark stylesheet and design tokens for FocusRAM."""

FLUENT_DARK_QSS = """
QMainWindow, QDialog {
    background-color: #0B1120;
    color: #F1F5F9;
    font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #E2E8F0;
    font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
}

/* Sidebar */
#Sidebar {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
}

#BrandTitle {
    font-size: 20px;
    font-weight: 700;
    color: #F8FAFC;
    letter-spacing: 0.3px;
}

#BrandSubtitle {
    font-size: 11px;
    color: #94A3B8;
}

QPushButton.NavButton {
    text-align: left;
    padding: 11px 16px;
    border: none;
    border-radius: 8px;
    background-color: transparent;
    color: #94A3B8;
    font-size: 13px;
    font-weight: 500;
}

QPushButton.NavButton:hover {
    background-color: #1E293B;
    color: #F8FAFC;
}

QPushButton.NavButton[active="true"] {
    background-color: #1D4ED8;
    color: #FFFFFF;
    font-weight: 600;
}

/* Cards */
QFrame.Card {
    background-color: #111C33;
    border: 1px solid #1E293B;
    border-radius: 12px;
}

QLabel.SectionTitle {
    font-size: 15px;
    font-weight: 600;
    color: #F8FAFC;
}

QLabel.PageTitle {
    font-size: 22px;
    font-weight: 700;
    color: #F8FAFC;
}

QLabel.MutedText {
    color: #94A3B8;
    font-size: 12px;
}

/* Buttons */
QPushButton.PrimaryButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 10px 18px;
    font-weight: 600;
    font-size: 13px;
}

QPushButton.PrimaryButton:hover {
    background-color: #3B82F6;
}

QPushButton.PrimaryButton:pressed {
    background-color: #1D4ED8;
}

QPushButton.SecondaryButton {
    background-color: #1E293B;
    color: #E2E8F0;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 9px 16px;
    font-weight: 500;
    font-size: 13px;
}

QPushButton.SecondaryButton:hover {
    background-color: #334155;
    border-color: #475569;
}

QPushButton.DangerButton {
    background-color: transparent;
    color: #F87171;
    border: 1px solid #7F1D1D;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 12px;
}

QPushButton.DangerButton:hover {
    background-color: #7F1D1D;
    color: #FFFFFF;
}

/* Tables */
QTableWidget {
    background-color: #111C33;
    alternate-background-color: #0F172A;
    border: 1px solid #1E293B;
    border-radius: 10px;
    gridline-color: #1E293B;
    selection-background-color: #1E3A8A;
    selection-color: #FFFFFF;
    outline: none;
}

QHeaderView::section {
    background-color: #0F172A;
    color: #94A3B8;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #1E293B;
    font-weight: 600;
    font-size: 12px;
}

QTableWidget::item {
    padding: 6px 10px;
    border-bottom: 1px solid #17233B;
}

/* Inputs */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #0F172A;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 7px 10px;
    color: #F8FAFC;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #3B82F6;
}

QCheckBox {
    spacing: 8px;
    font-size: 13px;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid #475569;
    background-color: #0F172A;
}

QCheckBox::indicator:checked {
    background-color: #2563EB;
    border-color: #3B82F6;
}

QScrollBar:vertical {
    background: #0B1120;
    width: 8px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #334155;
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: #475569;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""
