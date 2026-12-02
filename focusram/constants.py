"""Constants, protected Windows system safelist, and built-in presets."""

from typing import FrozenSet, List, Dict

APP_NAME = "FocusRAM"
APP_VERSION = "1.0.0"
APP_ID = "FocusRAM.Desktop.1"

# Hardcoded protected system processes that FocusRAM will NEVER terminate.
# Essential for system stability and Microsoft Store certification compliance.
PROTECTED_SYSTEM_PROCESSES: FrozenSet[str] = frozenset({
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "winlogon.exe",
    "services.exe",
    "lsass.exe",
    "lsaiso.exe",
    "svchost.exe",
    "fontdrvhost.exe",
    "dwm.exe",
    "explorer.exe",
    "sihost.exe",
    "taskhostw.exe",
    "ctfmon.exe",
    "conhost.exe",
    "runtimebroker.exe",
    "searchindexer.exe",
    "searchhost.exe",
    "startmenuexperiencehost.exe",
    "shellexperiencehost.exe",
    "textinputhost.exe",
    "audiodg.exe",
    "spoolsv.exe",
    "dashost.exe",
    "dllhost.exe",
    "wudfhost.exe",
    "memory compression",
    "msmpeng.exe",          # Windows Defender
    "nissrv.exe",           # Windows Defender Network Inspection
    "securityhealthservice.exe",
    "securityhealthsystray.exe",
    "sgrmbroker.exe",
    "smartscreen.exe",
    "vgc.exe",              # Riot Vanguard (avoid breaking anti-cheat)
    "vgtray.exe",
    "easyanticheat.exe",
    "easyanticheat_eos.exe",
    "beservice.exe",        # BattlEye
    "focusram.exe",
    "python.exe",
    "pythonw.exe",
})

# Default heavy apps & games that trigger automatic RAM optimization when launched.
DEFAULT_TRIGGER_APPS: List[Dict[str, object]] = [
    {"name": "Cyberpunk 2077", "process": "Cyberpunk2077.exe", "category": "Game", "enabled": True},
    {"name": "Valorant", "process": "VALORANT-Win64-Shipping.exe", "category": "Game", "enabled": True},
    {"name": "League of Legends", "process": "League of Legends.exe", "category": "Game", "enabled": True},
    {"name": "Counter-Strike 2", "process": "cs2.exe", "category": "Game", "enabled": True},
    {"name": "GTA V", "process": "GTA5.exe", "category": "Game", "enabled": True},
    {"name": "Elden Ring", "process": "eldenring.exe", "category": "Game", "enabled": True},
    {"name": "Genshin Impact", "process": "GenshinImpact.exe", "category": "Game", "enabled": True},
    {"name": "Minecraft (Java)", "process": "javaw.exe", "category": "Game", "enabled": False},
    {"name": "Adobe Premiere Pro", "process": "Adobe Premiere Pro.exe", "category": "Creative", "enabled": True},
    {"name": "Adobe After Effects", "process": "AfterFX.exe", "category": "Creative", "enabled": True},
    {"name": "Adobe Photoshop", "process": "Photoshop.exe", "category": "Creative", "enabled": True},
    {"name": "DaVinci Resolve", "process": "Resolve.exe", "category": "Creative", "enabled": True},
    {"name": "Blender", "process": "blender.exe", "category": "Creative", "enabled": True},
    {"name": "Unreal Engine Editor", "process": "UnrealEditor.exe", "category": "Dev", "enabled": True},
    {"name": "Android Studio", "process": "studio64.exe", "category": "Dev", "enabled": False},
    {"name": "Docker Desktop", "process": "Docker Desktop.exe", "category": "Dev", "enabled": False},
]

# Default background apps eligible to be gracefully closed to free RAM.
DEFAULT_BACKGROUND_RULES: List[Dict[str, object]] = [
    {"name": "Google Chrome", "process": "chrome.exe", "category": "Browser", "enabled": True, "relaunch": True},
    {"name": "Microsoft Edge", "process": "msedge.exe", "category": "Browser", "enabled": False, "relaunch": True},
    {"name": "Mozilla Firefox", "process": "firefox.exe", "category": "Browser", "enabled": False, "relaunch": True},
    {"name": "Opera / Opera GX", "process": "opera.exe", "category": "Browser", "enabled": False, "relaunch": True},
    {"name": "Spotify", "process": "Spotify.exe", "category": "Media", "enabled": True, "relaunch": True},
    {"name": "Discord", "process": "Discord.exe", "category": "Chat", "enabled": False, "relaunch": True},
    {"name": "Slack", "process": "slack.exe", "category": "Chat", "enabled": True, "relaunch": True},
    {"name": "Microsoft Teams", "process": "ms-teams.exe", "category": "Chat", "enabled": True, "relaunch": True},
    {"name": "Telegram Desktop", "process": "Telegram.exe", "category": "Chat", "enabled": False, "relaunch": True},
    {"name": "Zalo", "process": "Zalo.exe", "category": "Chat", "enabled": False, "relaunch": True},
    {"name": "OneDrive", "process": "OneDrive.exe", "category": "Cloud", "enabled": True, "relaunch": True},
    {"name": "Dropbox", "process": "Dropbox.exe", "category": "Cloud", "enabled": True, "relaunch": True},
    {"name": "Adobe Creative Cloud", "process": "Creative Cloud.exe", "category": "Utility", "enabled": True, "relaunch": False},
    {"name": "Notion", "process": "Notion.exe", "category": "Productivity", "enabled": True, "relaunch": True},
    {"name": "Figma", "process": "Figma.exe", "category": "Productivity", "enabled": True, "relaunch": True},
]
