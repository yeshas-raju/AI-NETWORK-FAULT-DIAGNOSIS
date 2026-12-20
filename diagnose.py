"""diagnose.py - the main program.

Usage:
    python diagnose.py cases/fault_07           (rules + AI + grounding check)
    python diagnose.py cases/fault_07 --no-ai   (rules only, no API call)
"""
import argparse

from grounding import check
from parser import load_case
from rules import run_rules


def main():
    parser = argparse.ArgumentParser(description="AI-assisted network fault diagnosis")
    parser.add_argument("case", help="path to a case folder, e.g. cases/fault_07")
    parser.add_argument("--no-ai", action="store_true", help="skip the Gemini call")
    args = parser.parse_args()

    case = load_case(args.case)
    findings = run_rules(case)

    print("=== Rule findings (compared to the healthy baseline) ===")
    if not findings:
        print("No differences from the healthy baseline.")
    for f in findings:
        tag = "ROOT CAUSE " if f["root_cause"] else "side effect"
        print(f"[{tag}] {f['device']}: {f['detail']}")

    if args.no_ai:
        return

    from ai_diagnose import diagnose   # only imported when we need it
    ai = diagnose(case, findings)

    print("\n=== AI diagnosis (Gemini) ===")
    print("Fault:", ai.get("fault_type"), "on", ai.get("device"), ai.get("interface") or "")
    print("Why:  ", ai.get("root_cause"))
    print("Evidence:")
    for line in ai.get("evidence", []):
        print("  -", line.strip())
    print("Fix commands:")
    for command in ai.get("fix_commands", []):
        print("  ", command)

    result = check(ai, case, findings)
    print("\n=== Grounding check ===")
    if result["passed"]:
        print("PASSED: the device, interface, evidence lines and fix commands are all real.")
    else:
        print("WARNING: the AI said things the output does not support:")
        for problem in result["problems"]:
            print("  -", problem)
    for warning in result["warnings"]:
        print("Note:", warning)


if __name__ == "__main__":
    main()