"""Unit tests for FocusRAM core engine, safelist, config, and Windows API."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

from focusram.config import AppConfig, ConfigManager
from focusram.engine import (
    ClosedAppRecord,
    ProcessGroup,
    RamOptimizerEngine,
    is_protected_process,
)
from focusram.win_api import MemoryStatus, get_memory_status


def test_protected_system_safelist() -> None:
    assert is_protected_process("explorer.exe") is True
    assert is_protected_process("SVCHOST.EXE") is True
    assert is_protected_process("csrss.exe") is True
    assert is_protected_process("MsMpEng.exe") is True
    assert is_protected_process("vgc.exe") is True
    assert is_protected_process("custom_app.exe", pid=os.getpid()) is True
    assert is_protected_process("chrome.exe") is False
    assert is_protected_process("Spotify.exe") is False


def test_config_manager_persistence(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.json"
    cm = ConfigManager(config_path=cfg_path)
    assert cfg_path.exists()
    cm.config.ram_threshold_percent = 72
    cm.config.language = "en"
    cm.save()

    cm2 = ConfigManager(config_path=cfg_path)
    assert cm2.config.ram_threshold_percent == 72
    assert cm2.config.language == "en"


def test_real_memory_status() -> None:
    mem = get_memory_status()
    assert mem.total_mb > 512
    assert 0.0 <= mem.percent <= 100.0
    assert mem.available_mb >= 0.0


def test_dry_run_skips_protected_and_active_triggers(tmp_path: Path) -> None:
    cm = ConfigManager(config_path=tmp_path / "config.json")
    cm.config.background_rules = [
        {"name": "Chrome", "process": "chrome.exe", "category": "Browser", "enabled": True, "relaunch": True},
        {"name": "Explorer", "process": "explorer.exe", "category": "OS", "enabled": True, "relaunch": False},
        {"name": "Blender", "process": "blender.exe", "category": "Creative", "enabled": True, "relaunch": False},
        {"name": "Spotify", "process": "Spotify.exe", "category": "Media", "enabled": False, "relaunch": True},
    ]
    engine = RamOptimizerEngine(cm, history_path=tmp_path / "history.jsonl")

    fake_groups = {
        "chrome.exe": ProcessGroup("chrome.exe", "chrome", [1001, 1002], 1250.5, "", False),
        "explorer.exe": ProcessGroup("explorer.exe", "explorer", [1003], 200.0, "", True),
        "blender.exe": ProcessGroup("blender.exe", "blender", [1004], 3200.0, "", False),
        "spotify.exe": ProcessGroup("Spotify.exe", "Spotify", [1005], 350.0, "", False),
    }

    event = engine.optimize_now(
        trigger_name="Blender",
        dry_run=True,
        running_groups=fake_groups,
        active_trigger_procs={"blender.exe"},
    )
    assert event.event_type == "dry_run"
    assert event.affected_apps == ["Chrome"]
    assert event.freed_mb == 1250.5
    assert len(engine.history) == 1


def test_poll_triggers_and_auto_restores(tmp_path: Path) -> None:
    cm = ConfigManager(config_path=tmp_path / "config.json")
    cm.config.ram_threshold_percent = 50
    cm.config.dry_run = True
    cm.config.auto_relaunch = True
    cm.config.trigger_apps = [
        {"name": "Cyberpunk 2077", "process": "Cyberpunk2077.exe", "category": "Game", "enabled": True}
    ]
    cm.config.background_rules = [
        {"name": "Chrome", "process": "chrome.exe", "category": "Browser", "enabled": True, "relaunch": True}
    ]
    engine = RamOptimizerEngine(cm, history_path=tmp_path / "history.jsonl")

    high_mem = MemoryStatus(total_mb=16384, available_mb=4096, used_mb=12288, percent=75.0)
    groups_with_game = {
        "cyberpunk2077.exe": ProcessGroup("Cyberpunk2077.exe", "Cyberpunk2077", [2001], 6000.0),
        "chrome.exe": ProcessGroup("chrome.exe", "chrome", [2002], 1500.0),
    }

    with patch("focusram.engine.get_memory_status", return_value=high_mem), patch.object(
        engine, "scan_processes", return_value=groups_with_game
    ):
        res1 = engine.poll_once()
        assert res1.active_triggers == ["Cyberpunk 2077"]
        assert res1.optimization_event is not None
        assert res1.optimization_event.affected_apps == ["Chrome"]

    # Simulate that Chrome was recorded for restore, then the game exits
    engine.closed_for_restore["chrome.exe"] = ClosedAppRecord(
        display_name="Chrome",
        process_name="chrome.exe",
        exe_path=str(tmp_path / "fake_chrome.exe"),
        freed_mb=1500.0,
        relaunch=True,
        closed_at="2026-12-02 08:30:00",
    )
    (tmp_path / "fake_chrome.exe").write_text("", encoding="utf-8")

    with patch("focusram.engine.get_memory_status", return_value=high_mem), patch.object(
        engine, "scan_processes", return_value={}
    ), patch("focusram.engine.subprocess.Popen") as mock_popen:
        res2 = engine.poll_once()
        assert res2.active_triggers == []
        assert res2.restore_event is not None
        assert res2.restore_event.affected_apps == ["Chrome"]
        mock_popen.assert_called_once()
