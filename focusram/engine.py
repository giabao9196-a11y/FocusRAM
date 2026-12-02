"""Core RAM monitoring, heavy-app trigger detection, and safe process optimizer."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import psutil

from .config import ConfigManager, get_app_data_dir
from .constants import PROTECTED_SYSTEM_PROCESSES
from .win_api import (
    MemoryStatus,
    get_memory_status,
    send_wm_close_to_pids,
    trim_process_working_set,
)


def normalize_proc_name(name: str) -> str:
    return (name or "").strip().lower()


def is_protected_process(proc_name: str, pid: Optional[int] = None) -> bool:
    """Return True if a process must NEVER be closed."""
    if pid is not None and pid == os.getpid():
        return True
    norm = normalize_proc_name(proc_name)
    if not norm:
        return True
    return norm in PROTECTED_SYSTEM_PROCESSES


@dataclass
class ProcessGroup:
    process_name: str
    display_name: str
    pids: List[int] = field(default_factory=list)
    memory_mb: float = 0.0
    exe_path: str = ""
    protected: bool = False


@dataclass
class ClosedAppRecord:
    display_name: str
    process_name: str
    exe_path: str
    freed_mb: float
    relaunch: bool
    closed_at: str


@dataclass
class OptimizationEvent:
    timestamp: str
    event_type: str  # "boost", "dry_run", "restore"
    trigger_name: str
    affected_apps: List[str]
    freed_mb: float
    details: str


@dataclass
class PollResult:
    memory: MemoryStatus
    active_triggers: List[str]
    top_processes: List[ProcessGroup]
    optimization_event: Optional[OptimizationEvent] = None
    restore_event: Optional[OptimizationEvent] = None


class RamOptimizerEngine:
    """Monitors heavy apps/games and safely closes/restores background apps."""

    def __init__(
        self,
        config_manager: ConfigManager,
        history_path: Optional[Path] = None,
    ) -> None:
        self.config_manager = config_manager
        self.history_path = history_path or (get_app_data_dir() / "history.jsonl")
        self.monitoring_enabled: bool = config_manager.config.auto_monitor
        self.active_triggers: Dict[str, str] = {}  # norm_proc -> display_name
        self.closed_for_restore: Dict[str, ClosedAppRecord] = {}
        self.session_freed_mb: float = 0.0
        self.history: List[OptimizationEvent] = self._load_history()

    @property
    def config(self):
        return self.config_manager.config

    def _load_history(self, limit: int = 100) -> List[OptimizationEvent]:
        events: List[OptimizationEvent] = []
        if not self.history_path.exists():
            return events
        try:
            lines = self.history_path.read_text(encoding="utf-8").splitlines()
            for line in lines[-limit:]:
                if not line.strip():
                    continue
                data = json.loads(line)
                events.append(OptimizationEvent(**data))
        except Exception:
            pass
        return events

    def _append_history(self, event: OptimizationEvent) -> None:
        self.history.append(event)
        if len(self.history) > 200:
            self.history = self.history[-200:]
        try:
            self.history_path.parent.mkdir(parents=True, exist_ok=True)
            with self.history_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(asdict(event), ensure_ascii=False) + "\n")
        except Exception:
            pass

    def clear_history(self) -> None:
        self.history.clear()
        try:
            if self.history_path.exists():
                self.history_path.unlink()
        except Exception:
            pass

    def scan_processes(self) -> Dict[str, ProcessGroup]:
        """Group all running processes by lowercase executable name."""
        groups: Dict[str, ProcessGroup] = {}
        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                info = proc.info
                raw_name = info.get("name") or ""
                if not raw_name:
                    continue
                norm = normalize_proc_name(raw_name)
                pid = int(info["pid"])
                mem_info = info.get("memory_info")
                mem_mb = (mem_info.rss / (1024 * 1024)) if mem_info else 0.0

                if norm not in groups:
                    groups[norm] = ProcessGroup(
                        process_name=raw_name,
                        display_name=raw_name[:-4] if norm.endswith(".exe") else raw_name,
                        pids=[pid],
                        memory_mb=mem_mb,
                        protected=is_protected_process(raw_name, pid),
                    )
                else:
                    grp = groups[norm]
                    grp.pids.append(pid)
                    grp.memory_mb += mem_mb
                    if is_protected_process(raw_name, pid):
                        grp.protected = True
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return groups

    def _resolve_exe_path(self, pids: List[int]) -> str:
        for pid in pids:
            try:
                exe = psutil.Process(pid).exe()
                if exe and os.path.exists(exe):
                    return exe
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return ""

    def detect_active_triggers(
        self, running_groups: Dict[str, ProcessGroup]
    ) -> Dict[str, str]:
        """Return currently running enabled trigger apps {norm_proc: display_name}."""
        detected: Dict[str, str] = {}
        for item in self.config.trigger_apps:
            if not item.get("enabled", True):
                continue
            norm = normalize_proc_name(str(item.get("process", "")))
            if norm and norm in running_groups:
                detected[norm] = str(item.get("name", norm))
        return detected

    def poll_once(self) -> PollResult:
        """Execute one monitoring tick: read RAM, detect triggers, optimize or restore."""
        mem = get_memory_status()
        running_groups = self.scan_processes()
        top_procs = sorted(
            running_groups.values(), key=lambda g: g.memory_mb, reverse=True
        )[:12]

        current_triggers = self.detect_active_triggers(running_groups)
        opt_event: Optional[OptimizationEvent] = None
        restore_event: Optional[OptimizationEvent] = None

        if self.monitoring_enabled:
            newly_launched = {
                k: v for k, v in current_triggers.items() if k not in self.active_triggers
            }
            if newly_launched and mem.percent >= self.config.ram_threshold_percent:
                trigger_label = ", ".join(newly_launched.values())
                opt_event = self.optimize_now(
                    trigger_name=trigger_label,
                    dry_run=self.config.dry_run,
                    running_groups=running_groups,
                    active_trigger_procs=set(current_triggers.keys()),
                )

            # All previously active heavy apps exited -> auto-relaunch closed apps
            if self.active_triggers and not current_triggers:
                if self.config.auto_relaunch and self.closed_for_restore:
                    exited_label = ", ".join(self.active_triggers.values())
                    restore_event = self.restore_closed_apps(trigger_name=exited_label)

        self.active_triggers = current_triggers
        return PollResult(
            memory=mem,
            active_triggers=list(current_triggers.values()),
            top_processes=top_procs,
            optimization_event=opt_event,
            restore_event=restore_event,
        )

    def optimize_now(
        self,
        trigger_name: str = "Manual",
        dry_run: bool = False,
        running_groups: Optional[Dict[str, ProcessGroup]] = None,
        active_trigger_procs: Optional[Set[str]] = None,
    ) -> OptimizationEvent:
        """Close enabled background apps safely and calculate freed RAM."""
        if running_groups is None:
            running_groups = self.scan_processes()
        if active_trigger_procs is None:
            active_trigger_procs = set(self.active_triggers.keys())

        closed_names: List[str] = []
        total_freed_mb = 0.0
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for rule in self.config.background_rules:
            if not rule.get("enabled", False):
                continue
            proc_raw = str(rule.get("process", ""))
            norm = normalize_proc_name(proc_raw)
            if not norm or norm not in running_groups:
                continue
            # Never close protected system processes or active trigger apps
            if is_protected_process(norm) or norm in active_trigger_procs:
                continue

            group = running_groups[norm]
            if group.protected:
                continue

            display_name = str(rule.get("name", group.display_name))
            relaunch = bool(rule.get("relaunch", True))

            if dry_run:
                closed_names.append(display_name)
                total_freed_mb += group.memory_mb
                continue

            exe_path = self._resolve_exe_path(group.pids)
            freed_for_app = self._close_process_group(group)
            if freed_for_app > 0 or not self._any_pid_alive(group.pids):
                closed_names.append(display_name)
                total_freed_mb += group.memory_mb
                if relaunch and exe_path:
                    self.closed_for_restore[norm] = ClosedAppRecord(
                        display_name=display_name,
                        process_name=group.process_name,
                        exe_path=exe_path,
                        freed_mb=group.memory_mb,
                        relaunch=True,
                        closed_at=now_str,
                    )

        if not dry_run and self.config.trim_working_set:
            # Safely trim FocusRAM's own working set to keep footprint minimal
            trim_process_working_set(os.getpid())

        if not dry_run:
            self.session_freed_mb += total_freed_mb

        event = OptimizationEvent(
            timestamp=now_str,
            event_type="dry_run" if dry_run else "boost",
            trigger_name=trigger_name,
            affected_apps=closed_names,
            freed_mb=round(total_freed_mb, 1),
            details=(
                f"{'Simulated' if dry_run else 'Closed'} {len(closed_names)} app(s), "
                f"~{total_freed_mb:.0f} MB"
            ),
        )
        self._append_history(event)
        return event

    def _close_process_group(self, group: ProcessGroup) -> float:
        """Gracefully close windows first (WM_CLOSE), then terminate remaining PIDs."""
        pids = [p for p in group.pids if p != os.getpid()]
        if not pids:
            return 0.0

        if self.config.graceful_close:
            sent = send_wm_close_to_pids(pids)
            if sent > 0:
                deadline = time.monotonic() + float(self.config.graceful_timeout_sec)
                while time.monotonic() < deadline:
                    if not self._any_pid_alive(pids):
                        return group.memory_mb
                    time.sleep(0.2)

        # Terminate any remaining background helper processes of the same app
        procs: List[psutil.Process] = []
        for pid in pids:
            try:
                p = psutil.Process(pid)
                if not is_protected_process(p.name(), pid):
                    p.terminate()
                    procs.append(p)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        if procs:
            _, alive = psutil.wait_procs(procs, timeout=2.0)
            for p in alive:
                try:
                    p.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

        return group.memory_mb

    @staticmethod
    def _any_pid_alive(pids: List[int]) -> bool:
        for pid in pids:
            if psutil.pid_exists(pid):
                try:
                    if psutil.Process(pid).is_running():
                        return True
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        return False

    def restore_closed_apps(self, trigger_name: str = "Manual") -> OptimizationEvent:
        """Relaunch background apps that were previously closed by FocusRAM."""
        restored: List[str] = []
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        items = list(self.closed_for_restore.items())
        self.closed_for_restore.clear()

        creation_flags = 0
        if sys.platform == "win32":
            creation_flags = (
                subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
            )

        for _, record in items:
            if not record.relaunch or not record.exe_path:
                continue
            if not os.path.exists(record.exe_path):
                continue
            try:
                subprocess.Popen(
                    [record.exe_path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=creation_flags,
                    close_fds=True,
                )
                restored.append(record.display_name)
            except Exception:
                continue

        event = OptimizationEvent(
            timestamp=now_str,
            event_type="restore",
            trigger_name=trigger_name,
            affected_apps=restored,
            freed_mb=0.0,
            details=f"Relaunched {len(restored)} app(s)",
        )
        if restored:
            self._append_history(event)
        return event
