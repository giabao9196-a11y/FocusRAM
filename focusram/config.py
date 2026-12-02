"""Configuration manager storing settings in %LOCALAPPDATA%\\FocusRAM (MSIX safe)."""

from __future__ import annotations

import copy
import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional

from .constants import APP_NAME, DEFAULT_BACKGROUND_RULES, DEFAULT_TRIGGER_APPS


def get_app_data_dir() -> Path:
    """Return MSIX-safe writable user data directory."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data) / APP_NAME
    else:
        base = Path.home() / f".{APP_NAME.lower()}"
    base.mkdir(parents=True, exist_ok=True)
    return base


@dataclass
class AppConfig:
    language: str = "vi"
    auto_monitor: bool = True
    auto_relaunch: bool = True
    graceful_close: bool = True
    graceful_timeout_sec: float = 3.0
    trim_working_set: bool = True
    dry_run: bool = False
    ram_threshold_percent: int = 50
    poll_interval_sec: float = 2.0
    start_with_windows: bool = False
    minimize_to_tray: bool = True
    show_notifications: bool = True
    trigger_apps: List[Dict[str, object]] = field(
        default_factory=lambda: copy.deepcopy(DEFAULT_TRIGGER_APPS)
    )
    background_rules: List[Dict[str, object]] = field(
        default_factory=lambda: copy.deepcopy(DEFAULT_BACKGROUND_RULES)
    )

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "AppConfig":
        defaults = cls()
        kwargs = {}
        for k, default_val in asdict(defaults).items():
            kwargs[k] = data.get(k, default_val)
        return cls(**kwargs)


class ConfigManager:
    def __init__(self, config_path: Optional[Path] = None) -> None:
        self.path = config_path or (get_app_data_dir() / "config.json")
        self.config = self.load()

    def load(self) -> AppConfig:
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                return AppConfig.from_dict(raw)
            except Exception:
                pass
        cfg = AppConfig()
        self.save(cfg)
        return cfg

    def save(self, config: Optional[AppConfig] = None) -> None:
        if config is not None:
            self.config = config
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.config.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
