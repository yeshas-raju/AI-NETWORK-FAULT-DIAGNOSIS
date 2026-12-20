"""rules.py - compare a case against the healthy baseline and flag what changed."""
from parser import load_case

BASELINE = load_case("cases/healthy")


def find_line(raw, *words):
    """Return the newest output line that contains all the words (log messages skipped)."""
    for line in reversed(raw.splitlines()):
        if line.startswith("%"):
            continue
        if all(word in line for word in words):
            return line.strip()
    return None


def check_interfaces(name, device, base):
    findings = []
    before = {i["name"]: i for i in base["interfaces"]}
    for iface in device["interfaces"]:
        old = before.get(iface["name"])
        if not old or old["status"] != "up" or old["protocol"] != "up":
            continue
        evidence = find_line(device["raw"], iface["name"], iface["status"])
        if iface["status"] == "administratively down":
            kind = "svi_down" if iface["name"].startswith("Vlan") else "interface_shutdown"
            findings.append({"type": kind, "device": name, "interface": iface["name"],
                             "root_cause": True, "evidence": evidence,
                             "detail": f"{iface['name']} was up, now administratively down"})
        elif iface["protocol"] == "down":
            findings.append({"type": "link_down", "device": name, "interface": iface["name"],
                             "root_cause": False, "evidence": evidence,
                             "detail": f"{iface['name']} is {iface['status']}/down, check the other end"})
        if iface["ip"] != old["ip"]:
            findings.append({"type": "ip_mismatch", "device": name, "interface": iface["name"],
                             "root_cause": True, "evidence": find_line(device["raw"], iface["name"], iface["ip"]),
                             "detail": f"{iface['name']} IP changed from {old['ip']} to {iface['ip']}"})
    return findings

def check_routes(name, device, base):
    findings = []
    now = {r["network"] for r in device["routes"]}
    for route in base["routes"]:
        if not route["code"].startswith("S") or route["network"] in now:
            continue
        network = route["network"].split("/")[0]
        configured = f"ip route {network} " in device["running_config"]
        if configured:
            detail = (f"static route {route['network']} is still configured but not in the "
                      f"routing table, its next hop {route['next_hop']} is unreachable")
        else:
            detail = f"static route {route['network']} via {route['next_hop']} was deleted from the config"
        evidence = None
        if network == "0.0.0.0":
            evidence = find_line(device["raw"], "Gateway of last resort is not set")
        findings.append({"type": "missing_route", "device": name, "interface": None,
                         "root_cause": not configured, "evidence": evidence, "detail": detail})
    return findings


def check_nat(name, device, base):
    findings = []
    for side in ("inside", "outside"):
        for iface in base["nat"][side]:
            if iface not in device["nat"][side]:
                label = "Inside Interfaces:" if side == "inside" else "Outside Interfaces:"
                findings.append({"type": "nat_misconfig", "device": name, "interface": iface,
                                 "root_cause": True, "evidence": find_line(device["raw"], label),
                                 "detail": f"{iface} is no longer a NAT {side} interface"})
    return findings


def check_trunks(name, device, base):
    findings = []
    for port, vlans in base["trunks"].items():
        if device["trunks"].get(port) != vlans:
            findings.append({"type": "vlan_not_on_trunk", "device": name, "interface": port,
                             "root_cause": True, "evidence": find_line(device["raw"], port),
                             "detail": f"trunk {port} allowed VLANs changed from {vlans} to {device['trunks'].get(port)}"})
    return findings


def run_rules(case):
    """Run every check on every device. Root causes come first."""
    findings = []
    for name, device in case["devices"].items():
        base = BASELINE["devices"].get(name)
        if not base:
            continue
        findings += check_interfaces(name, device, base)
        findings += check_routes(name, device, base)
        findings += check_nat(name, device, base)
        findings += check_trunks(name, device, base)
    findings.sort(key=lambda f: not f["root_cause"])
    return findings