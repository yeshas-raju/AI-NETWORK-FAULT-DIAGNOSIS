"""run_rules.py - run the rule checks on every case and compare to the answer key."""
from pathlib import Path

from parser import load_case
from rules import run_rules

correct = 0
cases = sorted(p for p in Path("cases").iterdir() if p.is_dir())
for folder in cases:
    case = load_case(folder)
    findings = run_rules(case)
    answer = case["answer"]

    if findings:
        top = findings[0]
        guess = (top["type"], top["device"])
    else:
        guess = ("none", None)
    right = guess == (answer["fault_type"], answer["device"])
    correct += right

    print(f"{case['name']:<9} rules say {guess[0]} on {guess[1]}  ->  {'CORRECT' if right else 'WRONG'}")
    for f in findings:
        tag = "ROOT " if f["root_cause"] else "side "
        print(f"     {tag} {f['detail']}")
        print(f"           evidence: {f['evidence']}")

print()
print(f"Rules alone: {correct} of {len(cases)} correct")