# AI-Assisted Network Fault Diagnosis

A Python tool that finds the root cause of a network outage from router and switch `show` output. Rule checks compare the network to a known-good baseline, Google Gemini explains the root cause and writes the IOS fix commands, and a grounding check verifies that every line the AI quotes really exists in the device output.

Built on my own Cisco Packet Tracer lab ([Enterprise Wireless Network Lab](https://github.com/yeshas-raju/Enterprise-Wireless-Network-Lab)): a 3650 layer 3 core switch (SVIs, DHCP), an edge router (NAT/PAT, static routes) and an ISP router with a web/DNS server.

## How it works

1. **Collect**: on each device I saved `show ip interface brief`, `show ip route`, `show ip nat statistics` (EDGE-R1), `show interfaces trunk` (CORE-SW) and `show running-config`, plus ping results from a wireless and a wired client. Each case is a folder in `cases/`.
2. **Break**: I created 8 faults on purpose and recorded the correct answer for each in `answer.json`, plus one healthy case.
3. **Parse**: `parser.py` uses regular expressions to turn raw CLI text into Python data: interfaces, routes, NAT inside/outside, trunk VLANs and client pings.
4. **Rule checks**: `rules.py` compares each case with the healthy baseline and separates **root causes** (an interface shut down or a static route deleted from the config) from **side effects** (a link down because the other end is shut, or a route gone because its next hop is unreachable).
5. **AI diagnosis**: `ai_diagnose.py` sends the output and the rule findings to Gemini, which returns JSON: fault type, device, interface, root cause, evidence lines and fix commands. It retries on 429/500/503 errors.
6. **Grounding check**: `grounding.py` flags an answer if the device or interface doesn't exist, if an evidence line can't be found in the real output, or if a fix command names a non-existent interface.
7. **Evaluate**: `evaluate.py` scores rules alone, Gemini with rules, and Gemini alone against the answer keys and saves everything in `results/`.

## Faults tested

| Case | Fault created | Device |
| --- | --- | --- |
| fault_01 | WAN interface G0/1 shut down | EDGE-R1 |
| fault_02 | Uplink G1/0/2 to the router shut down | CORE-SW |
| fault_03 | Default route to the ISP removed | EDGE-R1 |
| fault_04 | Return route to 10.10.0.0/16 removed | EDGE-R1 |
| fault_05 | Default route to the edge router removed | CORE-SW |
| fault_06 | Wrong IP on G0/0 (subnet mismatch with the core) | EDGE-R1 |
| fault_07 | `ip nat inside` removed from G0/0 | EDGE-R1 |
| fault_08 | Guest VLAN 30 SVI shut down | CORE-SW |
| healthy | No fault (the guest ACL blocking internal pings is by design) | none |

## Results

| Method | Correct root cause | Passed grounding |
| --- | --- | --- |
| Rules alone | 9 of 9 | n/a |
| Gemini with rule findings | 9 of 9 | 9 of 9 |
| Gemini alone (raw output only) | 9 of 9 | 9 of 9 |

**Accuracy: 9 of 9 for every method, and every AI answer passed the grounding check (18 of 18).** These are single, clear faults, so Gemini also solved them without the rules. The rules give a fast, free answer with no AI, and Gemini adds a plain-English explanation and the exact fix commands.

A first version of the grounding check flagged correct answers that quoted client ping lines, because it only searched device output. I fixed it to also search the ping summaries the AI was shown. Full per-case answers are in `results/`, and the summary is in `results/scorecard.txt`.

## Run it

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` file with `GEMINI_API_KEY=your_key` and `GEMINI_MODEL=your_model`, then:

```
python diagnose.py cases/fault_03          # rules + AI + grounding check
python diagnose.py cases/fault_03 --no-ai  # rules only
python run_rules.py                        # score the rules on every case
python evaluate.py                         # full scorecard (saves results, resumes after quota limits)
```

## Tools

Python, regular expressions, Google Gemini API (google-genai, JSON mode), python-dotenv, Cisco Packet Tracer, Cisco IOS

## Limitations

- Small test set: 8 faults and 1 healthy case, one fault at a time, on one lab topology.
- Output was collected by hand from Packet Tracer. On real devices this step would be automated with Netmiko or an API.
- The WLC and RADIUS server aren't included, so wireless and authentication faults aren't covered.
- The rules compare against one healthy baseline, so a planned change would also show up as a "fault".
- Gemini's free tier allows about 20 requests a day, so a full evaluation can take more than one day.