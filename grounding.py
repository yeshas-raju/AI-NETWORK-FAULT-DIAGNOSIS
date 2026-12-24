"""grounding.py - check Gemini's answer against the real output, so made-up facts are caught."""
from ai_diagnose import FAULT_TYPES, client_lines


def normalize(text):
    """Squash runs of spaces into one, so column spacing differences don't matter."""
    return " ".join(text.split())


def line_exists(quote, raw):
    """True if the quoted text appears inside one real line of the output."""
    quote = normalize(quote)
    return any(quote in normalize(line) for line in raw.splitlines())


def check(ai, case, findings):
    problems = []
    devices = case["devices"]

    # 1. The fault type must be one we allowed.
    if ai.get("fault_type") not in FAULT_TYPES:
        problems.append(f"unknown fault_type: {ai.get('fault_type')}")

    # 2. The device must exist (or be null for a healthy network).
    device = ai.get("device")
    if device is not None and device not in devices:
        problems.append(f"device {device} does not exist in this network")
        return {"passed": False, "problems": problems, "warnings": []}

    # 3. The interface must exist on that device.
    interface = ai.get("interface")
    if interface and device:
        names = [i["name"] for i in devices[device]["interfaces"]]
        if interface not in names:
            problems.append(f"{device} has no interface called {interface}")

    # 4. Every evidence line must really be in the device output or the client pings.
    all_raw = "\n".join(d["raw"] for d in devices.values())
    all_raw += "\n" + "\n".join(client_lines(case))
    for quote in ai.get("evidence", []):
        if not line_exists(quote, all_raw):
            problems.append(f"evidence not found in any output: {quote.strip()}")

    # 5. Interfaces named in the fix commands must exist on that device.
    for command in ai.get("fix_commands", []):
        parts = command.split()
        if device and len(parts) == 2 and parts[0] == "interface":
            names = [i["name"].lower() for i in devices[device]["interfaces"]]
            if parts[1].lower() not in names:
                problems.append(f"fix command uses an interface that does not exist: {command}")

    # 6. Compare with the rules' top root cause (a warning, not a failure).
    warnings = []
    roots = [f for f in findings if f["root_cause"]]
    if roots and (roots[0]["type"], roots[0]["device"]) != (ai.get("fault_type"), device):
        warnings.append(f"rules point to {roots[0]['type']} on {roots[0]['device']}, "
                        f"AI says {ai.get('fault_type')} on {device}")
    if not roots and ai.get("fault_type") != "none":
        warnings.append("rules found no root cause, but AI reports a fault")

    return {"passed": not problems, "problems": problems, "warnings": warnings}