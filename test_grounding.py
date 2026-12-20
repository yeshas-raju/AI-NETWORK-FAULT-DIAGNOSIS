from grounding import check
from parser import load_case
from rules import run_rules

case = load_case("cases/fault_07")
findings = run_rules(case)

real_answer = {
    "fault_type": "nat_misconfig",
    "device": "EDGE-R1",
    "interface": "GigabitEthernet0/0",
    "evidence": ["Outside Interfaces: GigabitEthernet0/1", "Inside Interfaces:",
                 "interface GigabitEthernet0/0", " ip address 10.10.255.1 255.255.255.252"],
    "fix_commands": ["configure terminal", "interface GigabitEthernet0/0", "ip nat inside", "end"],
}

fake_answer = {
    "fault_type": "missing_route",
    "device": "EDGE-R1",
    "interface": "GigabitEthernet0/3",
    "evidence": ["Inside Interfaces:", "%NAT-4-DISABLED: NAT inside removed on Gi0/0"],
    "fix_commands": ["configure terminal", "interface GigabitEthernet0/3", "ip nat inside", "end"],
}

print("Real Gemini answer:", check(real_answer, case, findings))
print()
print("Fake answer:", check(fake_answer, case, findings))