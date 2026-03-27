import json
import os
from datetime import datetime, timezone


def _ms_epoch_to_iso(ms: int | str) -> str:
    """Convert millisecond epoch (int or str) to ISO 8601 string."""
    ts = int(ms) / 1000.0
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def load_avatar_explorer() -> list[dict]:
    """Load items from AvatarExplorer V2 database."""
    path = os.path.join(
        os.environ.get("APPDATA", ""),
        "Avatar Explorer V2",
        "database",
        "items.json",
    )
    if not os.path.exists(path):
        return []

    with open(path, "r", encoding="utf-8") as f:
        items = json.load(f)

    result = []
    for item in items:
        booth_id = item.get("BoothId", -1)
        if booth_id == -1:
            continue
        created_date = item.get("CreatedDate", "0")
        result.append(
            {
                "booth_id": booth_id,
                "title": item.get("Title", ""),
                "author": item.get("Author", ""),
                "created_at_iso": _ms_epoch_to_iso(created_date),
                "source": "AvatarExplorer",
            }
        )
    return result


def load_konoasset() -> list[dict]:
    """Load items from KonoAsset metadata files."""
    pref_path = os.path.join(
        os.environ.get("LOCALAPPDATA", ""),
        "dev.konoasset.app",
        "preference.json",
    )
    if not os.path.exists(pref_path):
        return []

    with open(pref_path, "r", encoding="utf-8") as f:
        pref = json.load(f)

    data_dir = pref.get("data", {}).get("dataDirPath", "")
    if not data_dir or not os.path.isdir(data_dir):
        return []

    metadata_files = [
        "avatars.json",
        "avatarWearables.json",
        "otherAssets.json",
        "worldObjects.json",
    ]

    result = []
    for filename in metadata_files:
        meta_path = os.path.join(data_dir, "metadata", filename)
        if not os.path.exists(meta_path):
            continue
        with open(meta_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        items = raw.get("data", raw) if isinstance(raw, dict) else raw
        for item in items:
            desc = item.get("description", {})
            booth_id = desc.get("boothItemId", -1)
            if not booth_id or booth_id <= 0:
                continue
            created_at = desc.get("createdAt", 0)
            result.append(
                {
                    "booth_id": booth_id,
                    "title": desc.get("name", ""),
                    "author": "",
                    "created_at_iso": _ms_epoch_to_iso(created_at),
                    "source": "KonoAsset",
                }
            )
    return result


def load_all_items() -> dict[int, dict]:
    """Load and deduplicate items from all sources, keyed by booth_id."""
    combined: dict[int, dict] = {}

    for item in load_avatar_explorer():
        bid = item["booth_id"]
        if bid not in combined:
            combined[bid] = item
        else:
            # Merge: keep existing but add source
            existing = combined[bid]
            sources = existing.get("source", "")
            if item["source"] not in sources:
                existing["source"] = sources + "," + item["source"]

    for item in load_konoasset():
        bid = item["booth_id"]
        if bid not in combined:
            combined[bid] = item
        else:
            existing = combined[bid]
            sources = existing.get("source", "")
            if item["source"] not in sources:
                existing["source"] = sources + "," + item["source"]

    return combined
