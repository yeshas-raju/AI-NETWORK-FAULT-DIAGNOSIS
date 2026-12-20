"""parser.py - turn saved Packet Tracer output into Python data."""
import json
import re
from pathlib import Path

PROMPT = re.compile(r"^\s*[\w-]+(\(config[^)]*\))?[#>]")


def split_commands(text):
    """Split one device file into {"show ip route": "...output...", ...}."""
    commands = {}
    current = None
    lines = []
    for line in text.splitlines():
        line = line.replace("--More--", "").rstrip()
        if PROMPT.match(line):
            if current:
                commands[current] = "\n".join(lines)
            after_prompt = PROMPT.sub("", line).strip()
            current = after_prompt if after_prompt.startswith("show") else None
            lines = []
        elif current:
            lines.append(line)
    if current:
        commands[current] = "\n".join(lines)
    return commands

def parse_interfaces(output):
    """show ip interface brief -> list of interfaces with IP and status."""
    pattern = re.compile(
        r"^(\S+)\s+(\S+)\s+\S+\s+\S+\s+(administratively down|up|down)\s+(up|down)"
    )
    interfaces = []
    for line in output.splitlines():
        match = pattern.match(line.strip())
        if match and match.group(1) != "Interface":
            interfaces.append({
                "name": match.group(1),
                "ip": match.group(2),
                "status": match.group(3),
                "protocol": match.group(4),
            })
    return interfaces


def parse_routes(output):
    """show ip route -> list of routes (code, network, next hop or interface)."""
    pattern = re.compile(r"^([A-Z]\*?)\s+(\d+\.\d+\.\d+\.\d+/\d+)\s+(.*)$")
    routes = []
    for line in output.splitlines():
        match = pattern.match(line.strip())
        if match:
            via = re.search(r"via (\d+\.\d+\.\d+\.\d+)", match.group(3))
            connected = re.search(r"connected, (\S+)", match.group(3))
            routes.append({
                "code": match.group(1),
                "network": match.group(2),
                "next_hop": via.group(1) if via else None,
                "interface": connected.group(1) if connected else None,
            })
    return routes

def parse_nat(output):
    """show ip nat statistics -> which interfaces are NAT inside / outside."""
    nat = {"inside": [], "outside": []}
    for line in output.splitlines():
        if line.startswith("Inside Interfaces:"):
            nat["inside"] = line.split(":", 1)[1].replace(",", " ").split()
        elif line.startswith("Outside Interfaces:"):
            nat["outside"] = line.split(":", 1)[1].replace(",", " ").split()
    return nat


def parse_trunks(output):
    """show interfaces trunk -> {"Gig1/0/1": "10,20,30,40,70,80,99"}."""
    trunks = {}
    lines = output.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("Port") and "Vlans allowed on trunk" in line:
            for row in lines[i + 1:]:
                parts = row.split()
                if len(parts) != 2:
                    break
                trunks[parts[0]] = parts[1]
    return trunks


def parse_pings(text):
    """CLIENT.txt -> {"SALES-LT": [ {target, sent, received, unreachable_from}, ...]}."""
    pcs = {}
    pc = None
    ping = None
    for line in text.splitlines():
        line = line.strip()
        label = re.match(r"^===\s*(\S+)\s*===$", line)
        if label:
            pc = label.group(1)
            pcs[pc] = []
            continue
        start = re.match(r"^C:\\>\s*ping (\S+)", line)
        if start and pc:
            ping = {"target": start.group(1), "sent": 0, "received": 0,
                    "unreachable_from": []}
            pcs[pc].append(ping)
            continue
        if ping is None:
            continue
        stats = re.search(r"Sent = (\d+), Received = (\d+)", line)
        if stats:
            ping["sent"] = int(stats.group(1))
            ping["received"] = int(stats.group(2))
        error = re.match(r"^Reply from (\S+): Destination host unreachable", line)
        if error and error.group(1) not in ping["unreachable_from"]:
            ping["unreachable_from"].append(error.group(1))
    return pcs

def load_case(folder):
    """Read one case folder -> one dictionary with every device and client."""
    folder = Path(folder)
    case = {"name": folder.name, "devices": {}, "clients": {}, "answer": None}
    for file in sorted(folder.glob("*.txt")):
        text = file.read_text(encoding="utf-8", errors="ignore")
        if file.stem == "CLIENT":
            case["clients"] = parse_pings(text)
            continue
        commands = split_commands(text)
        case["devices"][file.stem] = {
            "raw": text,
            "interfaces": parse_interfaces(commands.get("show ip interface brief", "")),
            "routes": parse_routes(commands.get("show ip route", "")),
            "nat": parse_nat(commands.get("show ip nat statistics", "")),
            "trunks": parse_trunks(commands.get("show interfaces trunk", "")),
            "running_config": commands.get("show running-config", ""),
        }
    answer_file = folder / "answer.json"
    if answer_file.exists():
        case["answer"] = json.loads(answer_file.read_text(encoding="utf-8"))
    return case