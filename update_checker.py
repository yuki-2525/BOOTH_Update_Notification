from datetime import datetime, timezone


def get_latest_updated_at(api_response: dict) -> str | None:
    """Return the most recent updated_at across all variations/downloadables."""
    latest = None
    for variation in api_response.get("variations", []):
        for dl in variation.get("downloadables", []):
            updated_at = dl.get("updated_at")
            if not updated_at:
                continue
            if latest is None or updated_at > latest:
                latest = updated_at
    return latest


def _extract_variations(api_response: dict) -> list[dict]:
    """Extract variation summary (name + downloadables with updated_at)."""
    result = []
    for variation in api_response.get("variations", []):
        downloadables = [
            {"name": dl.get("name", ""), "updated_at": dl.get("updated_at", "")}
            for dl in variation.get("downloadables", [])
        ]
        result.append({"name": variation.get("name", ""), "downloadables": downloadables})
    return result


def _upsert_history(state: dict, booth_id: int, entry: dict) -> None:
    """Replace existing history entry for booth_id (mark unread), or append."""
    entry["read"] = False
    history = state["update_history"]
    for i, e in enumerate(history):
        if e.get("booth_id") == booth_id:
            history[i] = entry
            return
    history.append(entry)


def check_updates(
    all_items: dict[int, dict],
    api_results: dict[int, dict],
    state: dict,
) -> list[dict]:
    """Compare API results against stored state. Returns list of updated items.

    Mutates state in-place: registers baselines and updates last_updated_at.
    """
    updated = []
    now = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

    for booth_id, api_data in api_results.items():
        key = str(booth_id)
        item_info = all_items.get(booth_id, {})
        title = item_info.get("title") or api_data.get("name", str(booth_id))
        latest_updated_at = get_latest_updated_at(api_data)

        if latest_updated_at is None:
            continue

        if key not in state["items"]:
            # First time: register baseline from local data
            baseline = item_info.get("created_at_iso", latest_updated_at)
            state["items"][key] = {
                "title": title,
                "source": item_info.get("source", ""),
                "baseline": baseline,
                "last_updated_at": baseline,
                "variations": _extract_variations(api_data),
            }
            # If the API's updated_at is newer than baseline, treat as updated
            if latest_updated_at > baseline:
                variations = _extract_variations(api_data)
                entry = {
                    "booth_id": booth_id,
                    "title": title,
                    "detected_at": now,
                    "variations": variations,
                }
                updated.append(entry)
                _upsert_history(state, booth_id, entry)
                state["items"][key]["last_updated_at"] = latest_updated_at
                state["items"][key]["variations"] = variations
        else:
            stored = state["items"][key]
            stored_updated_at = stored.get("last_updated_at", stored.get("baseline", ""))
            if latest_updated_at > stored_updated_at:
                variations = _extract_variations(api_data)
                entry = {
                    "booth_id": booth_id,
                    "title": title,
                    "detected_at": now,
                    "variations": variations,
                }
                updated.append(entry)
                _upsert_history(state, booth_id, entry)
                stored["last_updated_at"] = latest_updated_at
                stored["variations"] = variations
                stored["title"] = title

    return updated
