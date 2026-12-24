"""evaluate.py - score the rules, Gemini with rules, and Gemini alone on every case."""
import json
import time
from pathlib import Path

from ai_diagnose import diagnose
from grounding import check
from parser import load_case
from rules import run_rules

RESULTS = Path("results")
RESULTS.mkdir(exist_ok=True)
report = []


def log(text=""):
    """Print a line and also keep it for the scorecard file."""
    print(text)
    report.append(text)


def verdict(fault_type, device, answer):
    return "CORRECT" if (fault_type, device) == (answer["fault_type"], answer["device"]) else "WRONG"


scores = {"rules": 0, "ai_with_rules": 0, "ai_alone": 0}
grounded = {"ai_with_rules": 0, "ai_alone": 0}
quota_used_up = False
cases = sorted(p for p in Path("cases").iterdir() if p.is_dir())

for folder in cases:
    case = load_case(folder)
    answer = case["answer"]
    findings = run_rules(case)
    roots = [f for f in findings if f["root_cause"]]
    rule_type, rule_device = (roots[0]["type"], roots[0]["device"]) if roots else ("none", None)

    log(f"===== {case['name']}  (answer: {answer['fault_type']} on {answer['device']}) =====")
    result = verdict(rule_type, rule_device, answer)
    scores["rules"] += result == "CORRECT"
    log(f"  rules          : {rule_type} on {rule_device}  -> {result}")

    path = RESULTS / f"{case['name']}.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    saved = {"answer": answer, "rules": [f["detail"] for f in findings]}
    for mode, given in (("ai_with_rules", findings), ("ai_alone", None)):
        if mode in old:
            ai = old[mode]["ai"]
            note = " (saved earlier)"
        elif quota_used_up:
            log(f"  {mode:<15}: SKIPPED, daily quota used up - run again tomorrow")
            continue
        else:
            try:
                ai = diagnose(case, given, tries=3)
            except Exception as e:
                log(f"  {mode:<15}: ERROR {str(e)[:80]}")
                if "429" in str(e):
                    quota_used_up = True
                continue
            note = ""
            time.sleep(5)
        result = verdict(ai.get("fault_type"), ai.get("device"), answer)
        scores[mode] += result == "CORRECT"
        ground = check(ai, case, findings)
        grounded[mode] += ground["passed"]
        log(f"  {mode:<15}: {ai.get('fault_type')} on {ai.get('device')}  -> {result}, "
            f"grounding {'PASSED' if ground['passed'] else 'FAILED'}{note}")
        for problem in ground["problems"]:
            log(f"      problem: {problem}")
        saved[mode] = {"ai": ai, "grounding": ground}

    path.write_text(json.dumps(saved, indent=2), encoding="utf-8")
    log()

n = len(cases)
log("===== SCORECARD =====")
log(f"Rules alone            : {scores['rules']} of {n} correct")
log(f"Gemini with rules      : {scores['ai_with_rules']} of {n} correct, "
    f"{grounded['ai_with_rules']} of {n} passed grounding")
log(f"Gemini alone (no rules): {scores['ai_alone']} of {n} correct, "
    f"{grounded['ai_alone']} of {n} passed grounding")

(RESULTS / "scorecard.txt").write_text("\n".join(report), encoding="utf-8")