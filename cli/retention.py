"""Apply only known Snapper defaults to the installed lab VM."""

from installer.recovery import snapper_policy as policy
from installer.workstation import workstation as ws


DEFAULTS = {"TIMELINE_CREATE": "no", "TIMELINE_LIMIT_HOURLY": "5", "TIMELINE_LIMIT_DAILY": "7"}
TIMER = "snapper-timeline.timer"


def changes(values):
    updates = []
    for key, default in DEFAULTS.items():
        target = policy.MODEL[key]
        if values.get(key) == target:
            continue
        if values.get(key) != default:
            raise ValueError("custom Snapper settings")
        updates.append(f"{key}={target}")
    return updates


def space_check(download=0):
    state = policy.audit()
    if (state["free_bytes"] - download < state["reserve_bytes"]
            or state["excess_bytes"] or state["qgroup"] == "unknown"):
        raise ValueError("insufficient or unknown snapshot headroom")
    return state


def snapshot(label):
    ws.vm_guard()
    space_check()
    number = ws.run("snapper", "-c", "root", "create", "--print-number", "--description", label)
    if not number.isdigit() or int(number) <= 0:
        raise ValueError("snapshot not confirmed")
    return int(number)


def apply():
    ws.vm_guard()
    before = space_check()
    values = policy.settings(ws.run(*policy.SNAPPER, "get-config"))
    updates = changes(values)
    enabled = ws.run("systemctl", "show", "--value", "--property=UnitFileState", TIMER)
    if (enabled not in {"enabled", "disabled"} or values["TIMELINE_CLEANUP"] != "yes"
            or before["timers"]["snapper-cleanup.timer"] != "active"):
        raise ValueError("check Snapper cleanup and timer policy")
    start = enabled != "enabled" or before["timers"][TIMER] != "active"
    if not updates and not start:
        return {"action": "unchanged", "retention": before}
    number = snapshot("Before Fron timeline settings")
    if updates:
        ws.run("snapper", "-c", "root", "set-config", *updates)
    if start:
        ws.run("systemctl", "enable", "--now", TIMER)
    after = policy.audit()
    if (changes(policy.settings(ws.run(*policy.SNAPPER, "get-config")))
            or after["timers"][TIMER] != "active"
            or ws.run("systemctl", "is-enabled", TIMER) != "enabled"):
        raise RuntimeError("check timeline settings after snapshot " + str(number))
    return {"action": "configured", "snapshot": number, "retention": after}
