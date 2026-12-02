"""Main Fluent desktop window, background monitor thread, dialogs, and system tray."""

from __future__ import annotations

from typing import Dict, List, Optional

from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..config import ConfigManager
from ..constants import APP_NAME, APP_VERSION
from ..engine import (
    OptimizationEvent,
    PollResult,
    ProcessGroup,
    RamOptimizerEngine,
    is_protected_process,
    normalize_proc_name,
)
from ..i18n import Translator
from ..win_api import set_windows_startup
from .theme import FLUENT_DARK_QSS
from .widgets import CircularRamGauge, RamSparklineChart, StatCard, build_app_icon


class MonitorWorker(QObject):
    """Background worker that polls RAM & running processes without freezing the UI."""

    polled = Signal(object)  # PollResult
    action_done = Signal(object)  # OptimizationEvent

    def __init__(self, engine: RamOptimizerEngine) -> None:
        super().__init__()
        self.engine = engine
        self._timer: Optional[QTimer] = None

    def start(self) -> None:
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        interval_ms = max(1000, int(self.engine.config.poll_interval_sec * 1000))
        self._timer.start(interval_ms)
        self._tick()

    def update_interval(self, seconds: float) -> None:
        if self._timer is not None:
            self._timer.setInterval(max(1000, int(seconds * 1000)))

    def stop(self) -> None:
        if self._timer is not None:
            self._timer.stop()

    def _tick(self) -> None:
        try:
            result = self.engine.poll_once()
            self.polled.emit(result)
        except Exception:
            pass

    def run_boost(self, dry_run: bool) -> None:
        try:
            event = self.engine.optimize_now(trigger_name="Manual", dry_run=dry_run)
            self.action_done.emit(event)
            self._tick()
        except Exception:
            pass

    def run_restore(self) -> None:
        try:
            event = self.engine.restore_closed_apps(trigger_name="Manual")
            self.action_done.emit(event)
            self._tick()
        except Exception:
            pass


class AddProcessDialog(QDialog):
    """Dialog to manually add a trigger app or background rule."""

    def __init__(self, tr: Translator, categories: List[str], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr.t("dialog_add_title"))
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Cyberpunk 2077 / Google Chrome")
        self.proc_edit = QLineEdit()
        self.proc_edit.setPlaceholderText("e.g. Cyberpunk2077.exe")
        self.cat_combo = QComboBox()
        self.cat_combo.addItems(categories)

        form.addRow(tr.t("dialog_name_label"), self.name_edit)
        form.addRow(tr.t("dialog_proc_label"), self.proc_edit)
        form.addRow(tr.t("dialog_cat_label"), self.cat_combo)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_values(self) -> tuple[str, str, str]:
        proc = self.proc_edit.text().strip()
        if proc and not proc.lower().endswith(".exe"):
            proc += ".exe"
        name = self.name_edit.text().strip() or (proc[:-4] if proc.lower().endswith(".exe") else proc)
        return name, proc, self.cat_combo.currentText()


class RunningAppPickerDialog(QDialog):
    """Dialog allowing user to pick an app directly from currently running processes."""

    def __init__(
        self,
        tr: Translator,
        groups: List[ProcessGroup],
        exclude_protected: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr.t("dialog_pick_title"))
        self.resize(540, 420)
        self.selected_group: Optional[ProcessGroup] = None

        layout = QVBoxLayout(self)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Filter process name...")
        self.search_edit.textChanged.connect(self._filter_rows)
        layout.addWidget(self.search_edit)

        self._groups = [
            g for g in sorted(groups, key=lambda x: x.memory_mb, reverse=True)
            if not (exclude_protected and g.protected)
        ]

        self.table = QTableWidget(len(self._groups), 3)
        self.table.setHorizontalHeaderLabels(
            [tr.t("col_app"), tr.t("col_process"), tr.t("col_ram")]
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self._accept_selected)

        for row, grp in enumerate(self._groups):
            self.table.setItem(row, 0, QTableWidgetItem(grp.display_name))
            self.table.setItem(row, 1, QTableWidgetItem(grp.process_name))
            self.table.setItem(row, 2, QTableWidgetItem(f"{grp.memory_mb:.1f}"))

        layout.addWidget(self.table)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept_selected)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _filter_rows(self, text: str) -> None:
        q = text.strip().lower()
        for row, grp in enumerate(self._groups):
            visible = (not q) or (q in grp.display_name.lower()) or (q in grp.process_name.lower())
            self.table.setRowHidden(row, not visible)

    def _accept_selected(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self._groups):
            self.selected_group = self._groups[row]
            self.accept()


class MainWindow(QMainWindow):
    """FocusRAM main Fluent Desktop Window."""

    request_boost = Signal(bool)
    request_restore = Signal()
    request_interval_update = Signal(float)

    def __init__(self, start_minimized: bool = False) -> None:
        super().__init__()
        self.config_manager = ConfigManager()
        self.engine = RamOptimizerEngine(self.config_manager)
        self.tr = Translator(self.config_manager.config.language)
        self._force_quit = False
        self._last_top_processes: List[ProcessGroup] = []

        self.setWindowTitle(f"{APP_NAME} — {self.tr.t('app_subtitle')}")
        self.setWindowIcon(build_app_icon(64))
        self.resize(1100, 720)
        self.setMinimumSize(940, 620)
        self.setStyleSheet(FLUENT_DARK_QSS)

        self._build_ui()
        self._build_tray()
        self._start_worker()
        self._refresh_tables()
        self._apply_language()

        if start_minimized and self.tray.isVisible():
            QTimer.singleShot(0, self.hide)

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ---- Sidebar ----
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(230)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(16, 20, 16, 16)
        sb_layout.setSpacing(8)

        brand = QLabel(f"{APP_NAME}")
        brand.setObjectName("BrandTitle")
        self.subtitle_lbl = QLabel(f"v{APP_VERSION} • Smart RAM Guard")
        self.subtitle_lbl.setObjectName("BrandSubtitle")
        sb_layout.addWidget(brand)
        sb_layout.addWidget(self.subtitle_lbl)

        self.status_pill = QLabel()
        self.status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_pill.setStyleSheet(
            "background-color: #064E3B; color: #34D399; border-radius: 12px; "
            "padding: 6px 10px; font-weight: 600; font-size: 12px;"
        )
        sb_layout.addSpacing(8)
        sb_layout.addWidget(self.status_pill)
        sb_layout.addSpacing(12)

        self.nav_buttons: List[QPushButton] = []
        nav_keys = [
            "nav_dashboard",
            "nav_triggers",
            "nav_rules",
            "nav_logs",
            "nav_settings",
        ]
        for idx, _ in enumerate(nav_keys):
            btn = QPushButton()
            btn.setProperty("class", "NavButton")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            self.nav_buttons.append(btn)
            sb_layout.addWidget(btn)

        sb_layout.addStretch(1)

        self.toggle_guard_btn = QPushButton()
        self.toggle_guard_btn.setProperty("class", "SecondaryButton")
        self.toggle_guard_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_guard_btn.clicked.connect(self._toggle_monitoring)
        sb_layout.addWidget(self.toggle_guard_btn)

        main_layout.addWidget(sidebar)

        # ---- Stacked Content Area ----
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_dashboard_page())
        self.pages.addWidget(self._build_triggers_page())
        self.pages.addWidget(self._build_rules_page())
        self.pages.addWidget(self._build_logs_page())
        self.pages.addWidget(self._build_settings_page())
        main_layout.addWidget(self.pages, 1)

        self._switch_page(0)

    def _build_dashboard_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        self.dash_title = QLabel()
        self.dash_title.setProperty("class", "PageTitle")
        layout.addWidget(self.dash_title)

        # Top Hero Row: Circular Gauge + Metric Cards + Quick Actions
        hero_card = QFrame()
        hero_card.setProperty("class", "Card")
        hero_layout = QHBoxLayout(hero_card)
        hero_layout.setContentsMargins(20, 16, 20, 16)
        hero_layout.setSpacing(20)

        self.ram_gauge = CircularRamGauge()
        hero_layout.addWidget(self.ram_gauge)

        right_col = QVBoxLayout()
        right_col.setSpacing(12)

        cards_grid = QGridLayout()
        cards_grid.setSpacing(10)
        self.card_used = StatCard("RAM In Use", "-- GB", "#38BDF8")
        self.card_free = StatCard("Available RAM", "-- GB", "#10B981")
        self.card_freed = StatCard("Freed (Session)", "0 MB", "#A78BFA")
        self.card_trigger = StatCard("Active Heavy App", "--", "#F59E0B")
        cards_grid.addWidget(self.card_used, 0, 0)
        cards_grid.addWidget(self.card_free, 0, 1)
        cards_grid.addWidget(self.card_freed, 1, 0)
        cards_grid.addWidget(self.card_trigger, 1, 1)
        right_col.addLayout(cards_grid)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.btn_boost_now = QPushButton()
        self.btn_boost_now.setProperty("class", "PrimaryButton")
        self.btn_boost_now.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_boost_now.clicked.connect(lambda: self.request_boost.emit(False))

        self.btn_dry_run = QPushButton()
        self.btn_dry_run.setProperty("class", "SecondaryButton")
        self.btn_dry_run.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dry_run.clicked.connect(lambda: self.request_boost.emit(True))

        self.btn_restore = QPushButton()
        self.btn_restore.setProperty("class", "SecondaryButton")
        self.btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_restore.clicked.connect(lambda: self.request_restore.emit())

        btn_row.addWidget(self.btn_boost_now)
        btn_row.addWidget(self.btn_dry_run)
        btn_row.addWidget(self.btn_restore)
        btn_row.addStretch(1)
        right_col.addLayout(btn_row)

        hero_layout.addLayout(right_col, 1)
        layout.addWidget(hero_card)

        # Sparkline Card
        chart_card = QFrame()
        chart_card.setProperty("class", "Card")
        chart_layout = QVBoxLayout(chart_card)
        chart_layout.setContentsMargins(16, 12, 16, 12)
        self.chart_title = QLabel()
        self.chart_title.setProperty("class", "SectionTitle")
        self.sparkline = RamSparklineChart(max_points=60)
        chart_layout.addWidget(self.chart_title)
        chart_layout.addWidget(self.sparkline)
        layout.addWidget(chart_card)

        # Top RAM Consumers Table
        self.top_title = QLabel()
        self.top_title.setProperty("class", "SectionTitle")
        layout.addWidget(self.top_title)

        self.top_table = QTableWidget(0, 4)
        self.top_table.setAlternatingRowColors(True)
        self.top_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.top_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.top_table.verticalHeader().setVisible(False)
        self.top_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.top_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.top_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.top_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.top_table, 1)

        return page

    def _build_triggers_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        self.triggers_title = QLabel()
        self.triggers_title.setProperty("class", "PageTitle")
        self.triggers_desc = QLabel()
        self.triggers_desc.setProperty("class", "MutedText")
        self.triggers_desc.setWordWrap(True)
        layout.addWidget(self.triggers_title)
        layout.addWidget(self.triggers_desc)

        bar = QHBoxLayout()
        self.btn_add_trigger = QPushButton()
        self.btn_add_trigger.setProperty("class", "PrimaryButton")
        self.btn_add_trigger.clicked.connect(self._add_trigger_manual)
        self.btn_pick_trigger = QPushButton()
        self.btn_pick_trigger.setProperty("class", "SecondaryButton")
        self.btn_pick_trigger.clicked.connect(self._pick_trigger_running)
        bar.addWidget(self.btn_add_trigger)
        bar.addWidget(self.btn_pick_trigger)
        bar.addStretch(1)
        layout.addLayout(bar)

        self.triggers_table = QTableWidget(0, 5)
        self.triggers_table.setAlternatingRowColors(True)
        self.triggers_table.verticalHeader().setVisible(False)
        self.triggers_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.triggers_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.triggers_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.triggers_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.triggers_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.triggers_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.triggers_table, 1)

        return page

    def _build_rules_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        self.rules_title = QLabel()
        self.rules_title.setProperty("class", "PageTitle")
        self.rules_desc = QLabel()
        self.rules_desc.setProperty("class", "MutedText")
        self.rules_desc.setWordWrap(True)
        layout.addWidget(self.rules_title)
        layout.addWidget(self.rules_desc)

        bar = QHBoxLayout()
        self.btn_add_rule = QPushButton()
        self.btn_add_rule.setProperty("class", "PrimaryButton")
        self.btn_add_rule.clicked.connect(self._add_rule_manual)
        self.btn_pick_rule = QPushButton()
        self.btn_pick_rule.setProperty("class", "SecondaryButton")
        self.btn_pick_rule.clicked.connect(self._pick_rule_running)
        bar.addWidget(self.btn_add_rule)
        bar.addWidget(self.btn_pick_rule)
        bar.addStretch(1)
        layout.addLayout(bar)

        self.rules_table = QTableWidget(0, 6)
        self.rules_table.setAlternatingRowColors(True)
        self.rules_table.verticalHeader().setVisible(False)
        self.rules_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.rules_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.rules_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.rules_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.rules_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.rules_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.rules_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.rules_table, 1)

        return page

    def _build_logs_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        top_row = QHBoxLayout()
        self.logs_title = QLabel()
        self.logs_title.setProperty("class", "PageTitle")
        self.btn_clear_logs = QPushButton()
        self.btn_clear_logs.setProperty("class", "SecondaryButton")
        self.btn_clear_logs.clicked.connect(self._clear_logs)
        top_row.addWidget(self.logs_title)
        top_row.addStretch(1)
        top_row.addWidget(self.btn_clear_logs)
        layout.addLayout(top_row)

        self.logs_desc = QLabel()
        self.logs_desc.setProperty("class", "MutedText")
        layout.addWidget(self.logs_desc)

        self.logs_table = QTableWidget(0, 5)
        self.logs_table.setAlternatingRowColors(True)
        self.logs_table.verticalHeader().setVisible(False)
        self.logs_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.logs_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.logs_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.logs_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.logs_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.logs_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.logs_table, 1)

        return page

    def _build_settings_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        self.settings_title = QLabel()
        self.settings_title.setProperty("class", "PageTitle")
        layout.addWidget(self.settings_title)

        card = QFrame()
        card.setProperty("class", "Card")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(20, 18, 20, 18)
        c_layout.setSpacing(12)

        cfg = self.config_manager.config

        self.chk_auto_monitor = QCheckBox()
        self.chk_auto_monitor.setChecked(cfg.auto_monitor)
        self.chk_auto_monitor.toggled.connect(self._save_settings)

        self.chk_auto_relaunch = QCheckBox()
        self.chk_auto_relaunch.setChecked(cfg.auto_relaunch)
        self.chk_auto_relaunch.toggled.connect(self._save_settings)

        self.chk_graceful = QCheckBox()
        self.chk_graceful.setChecked(cfg.graceful_close)
        self.chk_graceful.toggled.connect(self._save_settings)

        self.chk_trim = QCheckBox()
        self.chk_trim.setChecked(cfg.trim_working_set)
        self.chk_trim.toggled.connect(self._save_settings)

        self.chk_dry_run = QCheckBox()
        self.chk_dry_run.setChecked(cfg.dry_run)
        self.chk_dry_run.toggled.connect(self._save_settings)

        self.chk_startup = QCheckBox()
        self.chk_startup.setChecked(cfg.start_with_windows)
        self.chk_startup.toggled.connect(self._save_settings)

        self.chk_tray = QCheckBox()
        self.chk_tray.setChecked(cfg.minimize_to_tray)
        self.chk_tray.toggled.connect(self._save_settings)

        self.chk_notifs = QCheckBox()
        self.chk_notifs.setChecked(cfg.show_notifications)
        self.chk_notifs.toggled.connect(self._save_settings)

        for chk in (
            self.chk_auto_monitor,
            self.chk_auto_relaunch,
            self.chk_graceful,
            self.chk_trim,
            self.chk_dry_run,
            self.chk_startup,
            self.chk_tray,
            self.chk_notifs,
        ):
            c_layout.addWidget(chk)

        form = QFormLayout()
        form.setSpacing(10)

        self.lbl_threshold = QLabel()
        self.spin_threshold = QSpinBox()
        self.spin_threshold.setRange(0, 95)
        self.spin_threshold.setSuffix(" %")
        self.spin_threshold.setValue(int(cfg.ram_threshold_percent))
        self.spin_threshold.valueChanged.connect(self._save_settings)
        form.addRow(self.lbl_threshold, self.spin_threshold)

        self.lbl_interval = QLabel()
        self.spin_interval = QDoubleSpinBox()
        self.spin_interval.setRange(1.0, 30.0)
        self.spin_interval.setSingleStep(0.5)
        self.spin_interval.setSuffix(" s")
        self.spin_interval.setValue(float(cfg.poll_interval_sec))
        self.spin_interval.valueChanged.connect(self._save_settings)
        form.addRow(self.lbl_interval, self.spin_interval)

        self.lbl_lang = QLabel()
        self.combo_lang = QComboBox()
        self.combo_lang.addItem("Tiếng Việt", "vi")
        self.combo_lang.addItem("English", "en")
        self.combo_lang.setCurrentIndex(0 if cfg.language == "vi" else 1)
        self.combo_lang.currentIndexChanged.connect(self._on_language_changed)
        form.addRow(self.lbl_lang, self.combo_lang)

        c_layout.addSpacing(8)
        c_layout.addLayout(form)
        layout.addWidget(card)

        # Microsoft Store Safety Notice Card
        safety_card = QFrame()
        safety_card.setStyleSheet(
            "background-color: #0F2942; border: 1px solid #1E40AF; border-radius: 10px;"
        )
        s_layout = QVBoxLayout(safety_card)
        s_layout.setContentsMargins(16, 12, 16, 12)
        self.safety_label = QLabel()
        self.safety_label.setWordWrap(True)
        self.safety_label.setStyleSheet("color: #93C5FD; font-size: 12px;")
        s_layout.addWidget(self.safety_label)
        layout.addWidget(safety_card)

        layout.addStretch(1)
        scroll.setWidget(container)
        return scroll

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(build_app_icon(64), self)
        menu = QMenu()

        self.act_open = QAction(self)
        self.act_open.triggered.connect(self._restore_from_tray)
        self.act_boost = QAction(self)
        self.act_boost.triggered.connect(lambda: self.request_boost.emit(False))
        self.act_toggle = QAction(self)
        self.act_toggle.triggered.connect(self._toggle_monitoring)
        self.act_exit = QAction(self)
        self.act_exit.triggered.connect(self._quit_app)

        menu.addAction(self.act_open)
        menu.addAction(self.act_boost)
        menu.addAction(self.act_toggle)
        menu.addSeparator()
        menu.addAction(self.act_exit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _start_worker(self) -> None:
        self.worker_thread = QThread(self)
        self.worker = MonitorWorker(self.engine)
        self.worker.moveToThread(self.worker_thread)

        self.worker_thread.started.connect(self.worker.start)
        self.worker.polled.connect(self._on_polled)
        self.worker.action_done.connect(self._on_action_done)
        self.request_boost.connect(self.worker.run_boost)
        self.request_restore.connect(self.worker.run_restore)
        self.request_interval_update.connect(self.worker.update_interval)

        self.worker_thread.start()

    def _switch_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _apply_language(self) -> None:
        t = self.tr.t
        self.setWindowTitle(f"{APP_NAME} — {t('app_subtitle')}")
        nav_keys = [
            "nav_dashboard",
            "nav_triggers",
            "nav_rules",
            "nav_logs",
            "nav_settings",
        ]
        for btn, key in zip(self.nav_buttons, nav_keys):
            btn.setText(t(key))

        self.dash_title.setText(t("nav_dashboard"))
        self.card_used.set_title(t("card_ram_used"))
        self.card_free.set_title(t("card_ram_free"))
        self.card_freed.set_title(t("card_freed_session"))
        self.card_trigger.set_title(t("card_active_trigger"))
        self.btn_boost_now.setText(t("btn_boost_now"))
        self.btn_dry_run.setText(t("btn_dry_run"))
        self.btn_restore.setText(t("btn_restore_now"))
        self.chart_title.setText(t("ram_history_title"))
        self.top_title.setText(t("top_consumers_title"))
        self.top_table.setHorizontalHeaderLabels(
            [t("col_app"), t("col_process"), t("col_ram"), t("col_status")]
        )

        self.triggers_title.setText(t("nav_triggers"))
        self.triggers_desc.setText(t("triggers_desc"))
        self.btn_add_trigger.setText(t("btn_add_trigger"))
        self.btn_pick_trigger.setText(t("btn_pick_running"))
        self.triggers_table.setHorizontalHeaderLabels(
            ["", t("col_app"), t("col_process"), t("col_category"), t("col_action")]
        )

        self.rules_title.setText(t("nav_rules"))
        self.rules_desc.setText(t("rules_desc"))
        self.btn_add_rule.setText(t("btn_add_rule"))
        self.btn_pick_rule.setText(t("btn_pick_running"))
        self.rules_table.setHorizontalHeaderLabels(
            ["", t("col_app"), t("col_process"), t("col_category"), t("col_relaunch"), t("col_action")]
        )

        self.logs_title.setText(t("nav_logs"))
        self.logs_desc.setText(t("logs_desc"))
        self.btn_clear_logs.setText(t("btn_clear_logs"))
        self.logs_table.setHorizontalHeaderLabels(
            ["Time", "Type", "Trigger", "Apps", "RAM (MB)"]
        )

        self.settings_title.setText(t("nav_settings"))
        self.chk_auto_monitor.setText(t("setting_auto_monitor"))
        self.chk_auto_relaunch.setText(t("setting_auto_relaunch"))
        self.chk_graceful.setText(t("setting_graceful_close"))
        self.chk_trim.setText(t("setting_trim_working_set"))
        self.chk_dry_run.setText(t("setting_dry_run_default"))
        self.chk_startup.setText(t("setting_start_windows"))
        self.chk_tray.setText(t("setting_minimize_tray"))
        self.chk_notifs.setText(t("setting_notifications"))
        self.lbl_threshold.setText(t("setting_ram_threshold"))
        self.lbl_interval.setText(t("setting_poll_interval"))
        self.lbl_lang.setText(t("setting_language"))
        self.safety_label.setText(t("setting_safety_note"))

        self.act_open.setText(t("tray_open"))
        self.act_boost.setText(t("tray_boost"))
        self.act_toggle.setText(t("tray_toggle"))
        self.act_exit.setText(t("tray_exit"))

        self._update_status_badge()
        self._refresh_tables()

    def _update_status_badge(self) -> None:
        t = self.tr.t
        if not self.engine.monitoring_enabled:
            self.status_pill.setText(f"● {t('status_paused')}")
            self.status_pill.setStyleSheet(
                "background-color: #1E293B; color: #94A3B8; border-radius: 12px; "
                "padding: 6px 10px; font-weight: 600; font-size: 12px;"
            )
            self.toggle_guard_btn.setText(t("btn_resume"))
        elif self.engine.active_triggers:
            self.status_pill.setText(f"⚡ {t('status_boost_active')}")
            self.status_pill.setStyleSheet(
                "background-color: #3B0764; color: #D8B4FE; border-radius: 12px; "
                "padding: 6px 10px; font-weight: 600; font-size: 12px;"
            )
            self.toggle_guard_btn.setText(t("btn_pause"))
        else:
            self.status_pill.setText(f"● {t('status_monitoring')}")
            self.status_pill.setStyleSheet(
                "background-color: #064E3B; color: #34D399; border-radius: 12px; "
                "padding: 6px 10px; font-weight: 600; font-size: 12px;"
            )
            self.toggle_guard_btn.setText(t("btn_pause"))

    def _on_polled(self, result: PollResult) -> None:
        mem = result.memory
        used_gb = mem.used_mb / 1024.0
        total_gb = mem.total_mb / 1024.0
        free_gb = mem.available_mb / 1024.0

        self.ram_gauge.set_values(mem.percent, used_gb, total_gb)
        self.sparkline.push(mem.percent)
        self.card_used.set_value(f"{used_gb:.1f} GB ({mem.percent:.0f}%)")
        self.card_free.set_value(f"{free_gb:.1f} GB")
        self.card_freed.set_value(f"{self.engine.session_freed_mb:.0f} MB")

        if result.active_triggers:
            self.card_trigger.set_value(", ".join(result.active_triggers), "#C084FC")
        else:
            self.card_trigger.set_value(self.tr.t("none_detected"), "#94A3B8")

        self.tray.setToolTip(
            f"{APP_NAME} — RAM: {mem.percent:.0f}% ({used_gb:.1f}/{total_gb:.1f} GB)"
        )
        self._update_status_badge()

        # Update top RAM consumers table
        self._last_top_processes = result.top_processes
        self.top_table.setRowCount(len(result.top_processes))
        for row, grp in enumerate(result.top_processes):
            count_suffix = f" ({len(grp.pids)})" if len(grp.pids) > 1 else ""
            self.top_table.setItem(row, 0, QTableWidgetItem(f"{grp.display_name}{count_suffix}"))
            self.top_table.setItem(row, 1, QTableWidgetItem(grp.process_name))
            self.top_table.setItem(row, 2, QTableWidgetItem(f"{grp.memory_mb:.1f} MB"))
            status_text = "Protected (OS)" if grp.protected else "User App"
            self.top_table.setItem(row, 3, QTableWidgetItem(status_text))

        if result.optimization_event:
            self._handle_event_notification(result.optimization_event)
            self._refresh_logs_table()
        if result.restore_event:
            self._handle_event_notification(result.restore_event)
            self._refresh_logs_table()

    def _on_action_done(self, event: OptimizationEvent) -> None:
        self._handle_event_notification(event)
        self._refresh_logs_table()

    def _handle_event_notification(self, event: OptimizationEvent) -> None:
        if not self.config_manager.config.show_notifications or not self.tray.isVisible():
            return
        t = self.tr.t
        if event.event_type == "boost":
            self.tray.showMessage(
                t("notif_boost_title"),
                t("notif_boost_body", trigger=event.trigger_name, count=len(event.affected_apps), mb=event.freed_mb),
                QSystemTrayIcon.MessageIcon.Information,
                4000,
            )
        elif event.event_type == "dry_run":
            self.tray.showMessage(
                t("notif_boost_title"),
                t("notif_dry_body", trigger=event.trigger_name, count=len(event.affected_apps), mb=event.freed_mb),
                QSystemTrayIcon.MessageIcon.Information,
                4000,
            )
        elif event.event_type == "restore" and event.affected_apps:
            self.tray.showMessage(
                t("notif_restore_title"),
                t("notif_restore_body", trigger=event.trigger_name, count=len(event.affected_apps)),
                QSystemTrayIcon.MessageIcon.Information,
                4000,
            )

    def _refresh_tables(self) -> None:
        self._refresh_triggers_table()
        self._refresh_rules_table()
        self._refresh_logs_table()

    def _refresh_triggers_table(self) -> None:
        items = self.config_manager.config.trigger_apps
        self.triggers_table.setRowCount(len(items))
        for row, item in enumerate(items):
            chk = QCheckBox()
            chk.setChecked(bool(item.get("enabled", True)))
            chk.toggled.connect(lambda checked, idx=row: self._toggle_trigger(idx, checked))
            self.triggers_table.setCellWidget(row, 0, self._centered(chk))
            self.triggers_table.setItem(row, 1, QTableWidgetItem(str(item.get("name", ""))))
            self.triggers_table.setItem(row, 2, QTableWidgetItem(str(item.get("process", ""))))
            self.triggers_table.setItem(row, 3, QTableWidgetItem(str(item.get("category", "Game"))))

            del_btn = QPushButton(self.tr.t("btn_delete"))
            del_btn.setProperty("class", "DangerButton")
            del_btn.clicked.connect(lambda _=False, idx=row: self._delete_trigger(idx))
            self.triggers_table.setCellWidget(row, 4, self._centered(del_btn))

    def _refresh_rules_table(self) -> None:
        items = self.config_manager.config.background_rules
        self.rules_table.setRowCount(len(items))
        for row, item in enumerate(items):
            chk = QCheckBox()
            chk.setChecked(bool(item.get("enabled", False)))
            chk.toggled.connect(lambda checked, idx=row: self._toggle_rule(idx, checked))
            self.rules_table.setCellWidget(row, 0, self._centered(chk))
            self.rules_table.setItem(row, 1, QTableWidgetItem(str(item.get("name", ""))))
            self.rules_table.setItem(row, 2, QTableWidgetItem(str(item.get("process", ""))))
            self.rules_table.setItem(row, 3, QTableWidgetItem(str(item.get("category", "App"))))

            relaunch_chk = QCheckBox()
            relaunch_chk.setChecked(bool(item.get("relaunch", True)))
            relaunch_chk.toggled.connect(lambda checked, idx=row: self._toggle_rule_relaunch(idx, checked))
            self.rules_table.setCellWidget(row, 4, self._centered(relaunch_chk))

            del_btn = QPushButton(self.tr.t("btn_delete"))
            del_btn.setProperty("class", "DangerButton")
            del_btn.clicked.connect(lambda _=False, idx=row: self._delete_rule(idx))
            self.rules_table.setCellWidget(row, 5, self._centered(del_btn))

    def _refresh_logs_table(self) -> None:
        events = list(reversed(self.engine.history))
        self.logs_table.setRowCount(len(events))
        for row, ev in enumerate(events):
            self.logs_table.setItem(row, 0, QTableWidgetItem(ev.timestamp))
            self.logs_table.setItem(row, 1, QTableWidgetItem(ev.event_type.upper()))
            self.logs_table.setItem(row, 2, QTableWidgetItem(ev.trigger_name))
            apps_str = ", ".join(ev.affected_apps) if ev.affected_apps else "-"
            self.logs_table.setItem(row, 3, QTableWidgetItem(apps_str))
            self.logs_table.setItem(row, 4, QTableWidgetItem(f"{ev.freed_mb:.1f}"))

    @staticmethod
    def _centered(widget: QWidget) -> QWidget:
        wrapper = QWidget()
        lay = QHBoxLayout(wrapper)
        lay.setContentsMargins(6, 2, 6, 2)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(widget)
        return wrapper

    # ---- Trigger CRUD ----
    def _toggle_trigger(self, idx: int, enabled: bool) -> None:
        self.config_manager.config.trigger_apps[idx]["enabled"] = enabled
        self.config_manager.save()

    def _delete_trigger(self, idx: int) -> None:
        del self.config_manager.config.trigger_apps[idx]
        self.config_manager.save()
        self._refresh_triggers_table()

    def _add_trigger_manual(self) -> None:
        dlg = AddProcessDialog(self.tr, ["Game", "Creative", "Dev", "Other"], self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            name, proc, cat = dlg.get_values()
            if proc:
                self.config_manager.config.trigger_apps.append(
                    {"name": name, "process": proc, "category": cat, "enabled": True}
                )
                self.config_manager.save()
                self._refresh_triggers_table()

    def _pick_trigger_running(self) -> None:
        groups = list(self.engine.scan_processes().values())
        dlg = RunningAppPickerDialog(self.tr, groups, exclude_protected=True, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_group:
            g = dlg.selected_group
            self.config_manager.config.trigger_apps.append(
                {"name": g.display_name, "process": g.process_name, "category": "Game", "enabled": True}
            )
            self.config_manager.save()
            self._refresh_triggers_table()

    # ---- Background Rule CRUD ----
    def _toggle_rule(self, idx: int, enabled: bool) -> None:
        self.config_manager.config.background_rules[idx]["enabled"] = enabled
        self.config_manager.save()

    def _toggle_rule_relaunch(self, idx: int, relaunch: bool) -> None:
        self.config_manager.config.background_rules[idx]["relaunch"] = relaunch
        self.config_manager.save()

    def _delete_rule(self, idx: int) -> None:
        del self.config_manager.config.background_rules[idx]
        self.config_manager.save()
        self._refresh_rules_table()

    def _add_rule_manual(self) -> None:
        dlg = AddProcessDialog(
            self.tr, ["Browser", "Chat", "Media", "Cloud", "Productivity", "Utility"], self
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            name, proc, cat = dlg.get_values()
            if not proc:
                return
            if is_protected_process(proc):
                QMessageBox.warning(
                    self, APP_NAME, self.tr.t("dialog_protected_warn", proc=proc)
                )
                return
            self.config_manager.config.background_rules.append(
                {"name": name, "process": proc, "category": cat, "enabled": True, "relaunch": True}
            )
            self.config_manager.save()
            self._refresh_rules_table()

    def _pick_rule_running(self) -> None:
        groups = list(self.engine.scan_processes().values())
        dlg = RunningAppPickerDialog(self.tr, groups, exclude_protected=True, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_group:
            g = dlg.selected_group
            if is_protected_process(g.process_name):
                QMessageBox.warning(
                    self, APP_NAME, self.tr.t("dialog_protected_warn", proc=g.process_name)
                )
                return
            self.config_manager.config.background_rules.append(
                {
                    "name": g.display_name,
                    "process": g.process_name,
                    "category": "Utility",
                    "enabled": True,
                    "relaunch": True,
                }
            )
            self.config_manager.save()
            self._refresh_rules_table()

    def _clear_logs(self) -> None:
        self.engine.clear_history()
        self._refresh_logs_table()

    # ---- Settings & Tray ----
    def _save_settings(self) -> None:
        cfg = self.config_manager.config
        cfg.auto_monitor = self.chk_auto_monitor.isChecked()
        cfg.auto_relaunch = self.chk_auto_relaunch.isChecked()
        cfg.graceful_close = self.chk_graceful.isChecked()
        cfg.trim_working_set = self.chk_trim.isChecked()
        cfg.dry_run = self.chk_dry_run.isChecked()
        cfg.ram_threshold_percent = int(self.spin_threshold.value())
        cfg.poll_interval_sec = float(self.spin_interval.value())
        cfg.minimize_to_tray = self.chk_tray.isChecked()
        cfg.show_notifications = self.chk_notifs.isChecked()

        new_startup = self.chk_startup.isChecked()
        if new_startup != cfg.start_with_windows:
            cfg.start_with_windows = new_startup
            set_windows_startup(new_startup, APP_NAME)

        self.config_manager.save()
        self.request_interval_update.emit(cfg.poll_interval_sec)

    def _on_language_changed(self) -> None:
        lang = str(self.combo_lang.currentData() or "vi")
        self.config_manager.config.language = lang
        self.config_manager.save()
        self.tr.set_lang(lang)
        self._apply_language()

    def _toggle_monitoring(self) -> None:
        self.engine.monitoring_enabled = not self.engine.monitoring_enabled
        self._update_status_badge()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _quit_app(self) -> None:
        self._force_quit = True
        self.worker.stop()
        self.worker_thread.quit()
        self.worker_thread.wait(2000)
        self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event: QCloseEvent) -> None:
        if (
            not self._force_quit
            and self.config_manager.config.minimize_to_tray
            and self.tray.isVisible()
        ):
            event.ignore()
            self.hide()
        else:
            self._quit_app()
            event.accept()
