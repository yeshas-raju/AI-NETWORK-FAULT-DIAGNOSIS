"""run_ai.py - diagnose one case with Gemini (with the rule findings)."""
import json
import sys

from ai_diagnose import diagnose
from parser import load_case
from rules import run_rules

folder = sys.argv[1] if len(sys.argv) > 1 else "cases/fault_01"
case = load_case(folder)
findings = run_rules(case)

answer = diagnose(case, findings)
print(json.dumps(answer, indent=2))
print()
print("Answer key:", case["answer"]["fault_type"], "on", case["answer"]["device"])