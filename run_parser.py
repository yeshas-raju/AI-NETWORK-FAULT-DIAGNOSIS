"""run_parser.py - show the key facts the parser found in one case."""
import sys

from parser import load_case

folder = sys.argv[1] if len(sys.argv) > 1 else "cases/healthy"
case = load_case(folder)

print("Case:", case["name"])
for name, device in case["devices"].items():
    print()
    print("==", name)
    for iface in device["interfaces"]:
        if iface["ip"] != "unassigned":
            print(f"   {iface['name']:<20} {iface['ip']:<14} {iface['status']}/{iface['protocol']}")
    for route in device["routes"]:
        if route["code"].startswith("S"):
            print(f"   static route {route['network']:<14} via {route['next_hop']}")
    if device["nat"]["outside"]:
        print("   NAT inside:", device["nat"]["inside"], "outside:", device["nat"]["outside"])
    for port, vlans in device["trunks"].items():
        print("   trunk", port, "allows VLANs", vlans)

print()
for pc, pings in case["clients"].items():
    last = pings[-1]
    print(f"{pc}: last ping to {last['target']} got {last['received']}/{last['sent']}, "
          f"unreachable from {last['unreachable_from'] or 'nobody'}")
print()
print("Answer key:", case["answer"]["fault_type"], "on", case["answer"]["device"],
      case["answer"]["interface"] or "")