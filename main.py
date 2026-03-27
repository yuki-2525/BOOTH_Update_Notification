import os
import sys
import threading
import time
import winreg
from datetime import datetime, timezone

ITEM_RELOAD_INTERVAL = 24 * 3600
APP_NAME = "BOOTH Update Notification"
STARTUP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

from PIL import Image, ImageDraw
import pystray
import tkinter as tk

import data_loader
import booth_api
import update_checker
import storage
import ui_window

_icon: pystray.Icon | None = None
_state: dict = {}
_all_items: dict = {}
_tk_root: tk.Tk | None = None


# ---------------------------------------------------------------------------
# Tray icon image
# ---------------------------------------------------------------------------

def _make_icon_image(has_update: bool = False) -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    color = "#e74c3c" if has_update else "#3498db"
    draw.ellipse([4, 4, size - 4, size - 4], fill=color)
    draw.text((20, 14), "B", fill="white")
    return img


# ---------------------------------------------------------------------------
# Startup registration
# ---------------------------------------------------------------------------

def _startup_path() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    script = os.path.abspath(__file__)
    return f'"{pythonw}" "{script}"'


def _is_startup_registered() -> bool:
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0, winreg.KEY_READ)
        winreg.QueryValueEx(key, APP_NAME)
        winreg.CloseKey(key)
        return True
    except OSError:
        return False


def _set_startup(enable: bool) -> None:
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0, winreg.KEY_SET_VALUE)
    if enable:
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, _startup_path())
    else:
        try:
            winreg.DeleteValue(key, APP_NAME)
        except OSError:
            pass
    winreg.CloseKey(key)


# ---------------------------------------------------------------------------
# Update check logic
# ---------------------------------------------------------------------------

def _check_one(booth_id: int) -> None:
    item_info = _all_items.get(booth_id, {})
    api_data = booth_api.fetch_item(booth_id)
    if api_data is None:
        return

    updates = update_checker.check_updates(
        {booth_id: item_info}, {booth_id: api_data}, _state
    )

    now = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    _state["last_checked"] = now
    storage.save_state(_state)

    if updates and _state.get("notifications_enabled", True):
        title = updates[0]["title"]
        _notify("BOOTHアップデートあり", f"{title} が更新されました")
        if _icon:
            _icon.icon = _make_icon_image(has_update=True)


def _notify(title: str, message: str) -> None:
    if _icon:
        try:
            _icon.notify(message, title)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Background scheduler
# ---------------------------------------------------------------------------

def _reload_items_loop() -> None:
    while True:
        time.sleep(ITEM_RELOAD_INTERVAL)
        _all_items.clear()
        _all_items.update(data_loader.load_all_items())


def _scheduler_loop() -> None:
    _all_items.clear()
    _all_items.update(data_loader.load_all_items())
    threading.Thread(target=_reload_items_loop, daemon=True).start()

    while True:
        booth_ids = list(_all_items.keys())
        total = len(booth_ids)
        for i, booth_id in enumerate(booth_ids):
            if _icon:
                _icon.title = f"確認中 {i + 1}/{total}"
            _check_one(booth_id)
            time.sleep(5)
        if _icon:
            _icon.title = APP_NAME


# ---------------------------------------------------------------------------
# Tray menu actions
# ---------------------------------------------------------------------------

def _manual_check() -> None:
    _all_items.update(data_loader.load_all_items())
    booth_ids = list(_all_items.keys())
    for i, booth_id in enumerate(booth_ids):
        if _icon:
            _icon.title = f"確認中 {i + 1}/{len(booth_ids)}"
        _check_one(booth_id)
        if i < len(booth_ids) - 1:
            time.sleep(5)
    if _icon:
        _icon.title = APP_NAME


def _on_check_now(icon, item):
    threading.Thread(target=_manual_check, daemon=True).start()


def _on_show_list(icon, item):
    if _tk_root:
        _tk_root.after(0, lambda: ui_window.open_window(_tk_root, _state))


def _on_toggle_notifications(icon, item):
    current = _state.get("notifications_enabled", True)
    _state["notifications_enabled"] = not current
    storage.save_state(_state)


def _on_toggle_startup(icon, item):
    _set_startup(not _is_startup_registered())


def _on_quit(icon, item):
    if _tk_root:
        _tk_root.after(0, _tk_root.quit)
    icon.stop()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    global _icon, _state, _all_items, _tk_root

    _state = storage.load_state()
    if "notifications_enabled" not in _state:
        _state["notifications_enabled"] = True

    _tk_root = tk.Tk()
    _tk_root.withdraw()

    has_history = bool(_state.get("update_history"))
    img = _make_icon_image(has_update=has_history)

    menu = pystray.Menu(
        pystray.MenuItem("更新を確認", _on_check_now),
        pystray.MenuItem("更新一覧を表示", _on_show_list),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(
            "通知",
            _on_toggle_notifications,
            checked=lambda item: _state.get("notifications_enabled", True),
        ),
        pystray.MenuItem(
            "スタートアップ起動",
            _on_toggle_startup,
            checked=lambda item: _is_startup_registered(),
        ),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("終了", _on_quit),
    )

    _icon = pystray.Icon(APP_NAME, img, APP_NAME, menu)

    def _setup(icon):
        icon.visible = True
        threading.Thread(target=_scheduler_loop, daemon=True).start()

    threading.Thread(target=lambda: _icon.run(setup=_setup), daemon=True).start()
    _tk_root.mainloop()


if __name__ == "__main__":
    main()
