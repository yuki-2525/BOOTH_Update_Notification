import tkinter as tk
from tkinter import ttk
import webbrowser

import storage

BOOTH_ITEM_URL = "https://booth.pm/ja/items/{}"

BG     = "#1e1e2e"
BG2    = "#2a2a3e"
ACCENT = "#5b9bd5"
TEXT   = "#e0e0e0"
MUTED  = "#888"
FONT   = "Segoe UI"


def _fmt(dt: str) -> str:
    if not dt:
        return ""
    return dt.replace("T", " ")[:16].replace("-", "/")


def _latest_updated_at(entry: dict) -> str:
    latest = ""
    for var in entry.get("variations", []):
        for dl in var.get("downloadables", []):
            val = dl.get("updated_at", "")
            if val > latest:
                latest = val
    return latest


def _has_downloadables(entry: dict, state: dict) -> bool:
    variations = entry.get("variations") or \
        state.get("items", {}).get(str(entry.get("booth_id", "")), {}).get("variations", [])
    return any(dl for var in variations for dl in var.get("downloadables", []))


def open_window(parent: tk.Tk, state: dict) -> None:
    for widget in parent.winfo_children():
        if isinstance(widget, tk.Toplevel):
            widget.lift()
            widget.focus_force()
            return

    win = tk.Toplevel(parent)
    win.title("BOOTH Update Notification")
    win.geometry("760x560")
    win.minsize(600, 400)
    win.configure(bg=BG)
    _build(win, state)


def _build(win: tk.Toplevel, state: dict) -> None:
    sorted_hist: list[dict] = []

    # ── Header ──────────────────────────────────────────────────────
    header = tk.Frame(win, bg=BG, pady=10, padx=16)
    header.pack(fill=tk.X)
    count_var = tk.StringVar()
    tk.Label(header, textvariable=count_var, bg=BG, fg=TEXT,
             font=(FONT, 13, "bold")).pack(side=tk.LEFT)
    last_var = tk.StringVar()
    tk.Label(header, textvariable=last_var, bg=BG, fg=MUTED,
             font=(FONT, 10)).pack(side=tk.RIGHT)
    tk.Frame(win, bg="#3a3a5a", height=1).pack(fill=tk.X)

    # ── Toolbar ─────────────────────────────────────────────────────
    toolbar = tk.Frame(win, bg=BG2, pady=6, padx=16)
    toolbar.pack(fill=tk.X)

    def _tbtn(text, cmd, color=ACCENT):
        tk.Button(toolbar, text=text, command=cmd,
                  bg=color, fg="white", relief=tk.FLAT,
                  font=(FONT, 10), padx=10, pady=3,
                  cursor="hand2", activebackground=color, activeforeground="white"
                  ).pack(side=tk.LEFT, padx=(0, 6))

    tk.Frame(win, bg="#3a3a5a", height=1).pack(fill=tk.X)

    # ── Treeview ────────────────────────────────────────────────────
    tree_frame = tk.Frame(win, bg=BG)
    tree_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)

    style = ttk.Style()
    style.theme_use("clam")
    style.configure("T.Treeview",
                    background=BG2, fieldbackground=BG2,
                    foreground=TEXT, rowheight=26,
                    font=(FONT, 10), indent=20)
    style.configure("T.Treeview.Heading",
                    background=BG, foreground=MUTED,
                    font=(FONT, 10, "bold"), relief=tk.FLAT)
    style.map("T.Treeview",
              background=[("selected", "#3a4a6a")],
              foreground=[("selected", TEXT)],
              fieldbackground=[("selected", "#3a4a6a")])

    tree = ttk.Treeview(tree_frame, style="T.Treeview",
                        show="tree", selectmode="extended")
    tree.column("#0", stretch=True)
    sb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    sb.pack(side=tk.RIGHT, fill=tk.Y)
    tree.pack(fill=tk.BOTH, expand=True)

    tree.tag_configure("item", foreground=ACCENT, font=(FONT, 10, "bold"))
    tree.tag_configure("var",  foreground=TEXT,   font=(FONT, 10))
    tree.tag_configure("dl",   foreground=MUTED,  font=(FONT, 9))

    def _visible_descendants(iid):
        result = [iid]
        if tree.item(iid, "open"):
            for ch in tree.get_children(iid):
                result.extend(_visible_descendants(ch))
        return result

    def _on_click(event):
        item = tree.identify_row(event.y)
        if not item:
            return
        root = item
        while tree.parent(root):
            root = tree.parent(root)
        tree.item(item, open=not tree.item(item, "open"))
        tree.selection_set(_visible_descendants(root))
        return "break"

    tree.bind("<Button-1>", _on_click)
    tree.bind("<Double-1>", lambda e: "break")

    # ── Logic ───────────────────────────────────────────────────────
    def _refresh() -> None:
        nonlocal sorted_hist
        history = [e for e in state.get("update_history", [])
                   if not e.get("read", False) and _has_downloadables(e, state)]
        sorted_hist = sorted(history, key=_latest_updated_at, reverse=True)
        count_var.set(f"更新履歴  {len(sorted_hist)} 件")
        last_var.set(f"最終確認: {_fmt(state.get('last_checked', '')) or '未取得'}")

        tree.delete(*tree.get_children())
        for idx, entry in enumerate(sorted_hist):
            iid = f"item_{idx}"
            title = entry.get("title", str(entry.get("booth_id", "")))
            tree.insert("", tk.END, iid=iid, text=title,
                        open=False, tags=("item",))

            variations = entry.get("variations") or \
                state.get("items", {}).get(str(entry.get("booth_id", "")), {}).get("variations", [])

            for vi, var in enumerate(variations):
                var_name = var.get("name")
                dls = var.get("downloadables", [])
                if var_name:
                    var_iid = f"{iid}_v{vi}"
                    tree.insert(iid, tk.END, iid=var_iid,
                                text=var_name,
                                open=False, tags=("var",))
                    for dl in dls:
                        tree.insert(var_iid, tk.END,
                                    text=f"{dl.get('name', '')}  →  {_fmt(dl.get('updated_at', ''))}",
                                    tags=("dl",))
                else:
                    for dl in dls:
                        tree.insert(iid, tk.END,
                                    text=f"{dl.get('name', '')}  →  {_fmt(dl.get('updated_at', ''))}",
                                    tags=("dl",))

    def _entry_of_selection() -> dict | None:
        sel = tree.selection()
        if not sel:
            return None
        iid = sel[0]
        while tree.parent(iid):
            iid = tree.parent(iid)
        try:
            idx = int(iid.split("_")[1])
            return sorted_hist[idx] if idx < len(sorted_hist) else None
        except (IndexError, ValueError):
            return None

    def _open_selected() -> None:
        e = _entry_of_selection()
        if e:
            webbrowser.open(BOOTH_ITEM_URL.format(e.get("booth_id", "")))

    def _dismiss_selected() -> None:
        e = _entry_of_selection()
        if not e:
            return
        e["read"] = True
        storage.save_state(state)
        _refresh()

    def _mark_all_read() -> None:
        for e in state.get("update_history", []):
            e["read"] = True
        storage.save_state(state)
        _refresh()

    _tbtn("更新", _refresh)
    _tbtn("BOOTHで開く", _open_selected)
    _tbtn("既読", _dismiss_selected, color="#555")
    _tbtn("すべて既読", _mark_all_read, color="#555")

    _refresh()
