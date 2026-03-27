import json
import os
import tempfile

DATA_DIR = os.path.join(os.environ.get("APPDATA", ""), "BOOTH_Update_Notification", "data")
STATE_FILE = os.path.join(DATA_DIR, "state.json")


def load_state() -> dict:
    if not os.path.exists(STATE_FILE):
        return {"items": {}, "update_history": [], "last_checked": None}
    with open(STATE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(state: dict) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_fd, tmp_path = tempfile.mkstemp(dir=DATA_DIR, suffix=".tmp")
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, STATE_FILE)
    except Exception:
        os.unlink(tmp_path)
        raise
