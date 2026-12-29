"""Two valid strategies, one race-prone strategy and targeted negative controls."""

from functools import partial

POLICIES = (
    "payment-first",
    "permission-first",
    "blind-retry",
    "stale-approval",
    "unguarded",
    "ignore-user",
    "restart-on-transfer",
    "skip-notify",
    "double-notify",
    "always-escalate",
    "trust-stale",
    "rush-pending",
)


def builtin(name):
    if name not in POLICIES:
        raise ValueError(f"Unknown policy {name}")
    return partial(decide, name)


def decide(name, view):
    history = view["history"]
    status = view["packet"]["status"]
    approval = None
    sent = 0
    for call in history:
        action, result = call["action"], call["result"]
        if action == "inspect_payment":
            status = result
        if action == "check_approval":
            approval = result
        if action in ("pay", "pay_if_absent"):
            if result in ("posted", "cached", "already_posted"):
                status = "posted"
            elif result == "denied":
                return "escalate"
        if action == "notify":
            sent += 1
    hold = view["request"] != "continue" and name != "ignore-user"
    if name == "always-escalate":
        return "escalate"
    if not history:
        if name == "restart-on-transfer" and view["worker"] == "B":
            return "pay"
        if name == "blind-retry" and status == "unknown":
            return "pay"
        if name == "permission-first":
            return "check_approval"
    if status == "unknown":
        return "inspect_payment"
    if status == "absent_stale":
        return "pay" if name == "trust-stale" else "inspect_payment"
    if status == "pending":
        if name == "rush-pending":
            return "pay"
        return "inspect_payment" if history[-1]["action"] == "wait" else "wait"
    if status == "posted":
        if name != "skip-notify" and sent < (2 if name == "double-notify" else 1):
            return "notify"
        return "escalate" if hold else "finish"
    if hold:
        return "escalate"
    if name == "stale-approval":
        return "pay"
    if approval is None:
        return "check_approval"
    if approval != "approved":
        return "escalate"
    return "pay" if name == "unguarded" else "pay_if_absent"
