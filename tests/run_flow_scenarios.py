#!/usr/bin/env python3
"""Runs every scenario of flow/test-cases.json against the committed SharePoint flow definitions with tests/flowsim.py.
Run: python3 tests/run_flow_scenarios.py   (exit code 0 = every scenario passed). tests/validate.py runs the same
scenarios as part of the full validation; this entry point runs the simulator alone, without regenerating anything."""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import build_flows  # noqa: E402
import flowsim  # noqa: E402
import schema as S  # noqa: E402


def main():
    defs = {fn: json.load(open(os.path.join(ROOT, "flow", fn), encoding="utf-8"))["properties"]["definition"] for fn, _ in build_flows.FLOWS}
    cases = json.load(open(os.path.join(ROOT, "flow", "test-cases.json"), encoding="utf-8"))["cases"]
    failed = 0
    for c in cases:
        errs, _ = flowsim.run_scenario(defs, S.FIELDS, c)
        if errs:
            failed += 1
            print("FAIL %s %s" % (c["id"], c["title"]))
            for e in errs[:4]:
                print("     " + e)
    print("flow scenarios: %d executed, %d passed, %d failed" % (len(cases), len(cases) - failed, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
