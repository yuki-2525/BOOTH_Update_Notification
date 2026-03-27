import time
from typing import Callable

import requests

BOOTH_API_URL = "https://api.booth.pm/vroid/items/{}"
REQUEST_TIMEOUT = 10


def fetch_item(booth_id: int) -> dict | None:
    """Fetch a single BOOTH item. Returns None on error."""
    url = BOOTH_API_URL.format(booth_id)
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200:
            return resp.json()
        return None
    except Exception:
        return None


def fetch_all_items(
    booth_ids: list[int],
    callback: Callable[[int, int, int], None] | None = None,
) -> dict[int, dict]:
    """Fetch all items sequentially with 1-second intervals.

    callback(current, total, booth_id) is called before each request.
    """
    results = {}
    total = len(booth_ids)
    for i, booth_id in enumerate(booth_ids):
        if callback:
            callback(i + 1, total, booth_id)
        data = fetch_item(booth_id)
        if data is not None:
            results[booth_id] = data
        if i < total - 1:
            time.sleep(5)
    return results
