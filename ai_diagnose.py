"""ai_diagnose.py - ask Gemini for a root cause, evidence and fix commands."""
import json
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from parser import split_commands

load_dotenv()

FAULT_TYPES = ["none", "interface_shutdown", "svi_down", "missing_route",
               "ip_mismatch", "nat_misconfig", "vlan_not_on_trunk", "other"]

NETWORK = """Lab topology (Cisco Packet Tracer):
- SALES-LT (wireless, gateway 10.10.99.1) and GUEST-TEST-PC (wired VLAN 30, gateway 10.10.30.1)
  connect to CORE-SW, a layer 3 switch with SVIs Vlan10-Vlan99 and a default route to EDGE-R1.
- CORE-SW Gi1/0/2 (10.10.255.2/30) <-> EDGE-R1 Gi0/0 (10.10.255.1/30, NAT inside).
- EDGE-R1 Gi0/1 (203.0.113.1/30, NAT outside) <-> ISP-R Gi0/0 (203.0.113.2/30).
- ISP-R Gi0/1 8.8.8.1/24 <-> web/DNS server 8.8.8.8.
- By design, the GUEST-IN ACL blocks guests from all 10.x.x.x addresses, including their own gateway."""

PROMPT = """You are a senior network engineer troubleshooting a fault.

{network}

Below are the client ping results and the show command output from every
router and switch.{findings_intro}

Find the ONE root cause. If the network is working as designed, use fault_type "none". Reply with JSON only, in exactly this shape:
{{
  "fault_type": one of {fault_types},
  "device": "the hostname where the fault is, or null if none",
  "interface": "the full interface name, e.g. GigabitEthernet0/1, or null",
  "root_cause": "2-3 plain-English sentences explaining the cause and why users are affected",
  "evidence": ["2-4 lines copied EXACTLY, character for character, from the client or device output below, never from the rule findings"],
  "fix_commands": ["the IOS commands to fix it, in order, starting with configure terminal"]
}}
{findings}
=== CLIENT PINGS ===
{clients}
{devices}"""


def client_lines(case):
    """One summary line per client ping, e.g. 'SALES-LT: ping 8.8.8.8 received 4/4, ...'."""
    lines = []
    for pc, pings in case["clients"].items():
        for ping in pings:
            lines.append(f"{pc}: ping {ping['target']} received {ping['received']}/{ping['sent']}, "
                         f"unreachable replies from {ping['unreachable_from'] or 'nobody'}")
    return lines


def build_prompt(case, findings=None):
    """Turn one case (and optionally the rule findings) into the text we send."""
    clients = client_lines(case)

    devices = []
    for name, device in case["devices"].items():
        for command, output in split_commands(device["raw"]).items():
            devices.append(f"=== {name}#{command} ===\n{output.strip()}")

    if findings is None:
        findings_intro, findings_text = "", ""
    else:
        findings_intro = ("\nA Python script compared this network to its healthy baseline. "
                          "Its findings are listed first; use them, but check them against the output.")
        lines = [f"- [{'ROOT' if f['root_cause'] else 'side effect'}] {f['device']}: {f['detail']}"
                 for f in findings] or ["- no differences from the healthy baseline"]
        findings_text = "\n=== RULE FINDINGS ===\n" + "\n".join(lines) + "\n"

    return PROMPT.format(network=NETWORK, findings_intro=findings_intro,
                         fault_types=FAULT_TYPES, findings=findings_text,
                         clients="\n".join(clients), devices="\n\n".join(devices))


def diagnose(case, findings=None, tries=4):
    """Send the prompt to Gemini and return its answer as a Python dictionary."""
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    model = os.environ["GEMINI_MODEL"]
    prompt = build_prompt(case, findings)

    for attempt in range(1, tries + 1):
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
            return json.loads(response.text)
        except errors.APIError as e:
            if e.code not in (429, 500, 503) or attempt == tries:
                raise
            wait = 10 * attempt
            print(f"Gemini busy (error {e.code}). Try {attempt} of {tries} failed, waiting {wait}s...")
            time.sleep(wait)