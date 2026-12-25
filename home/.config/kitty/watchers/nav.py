def on_set_user_var(boss, window, data):
    edge = data.get("value")
    if data.get("key") != "KITTY_NAV" or edge not in ("left", "right", "top", "bottom"):
        return

    tab = window.tabref()
    if tab is not None and tab.active_window is window:
        tab.neighboring_window(edge)
