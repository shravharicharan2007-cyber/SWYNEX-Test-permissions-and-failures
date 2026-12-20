"""Validation tests for the simulated support triage agent.

Runs real observations through check_case()/handle_case() and builds every
validation row from those results. A row passes only when the observed
string equals the expected string.

Test ids:
  T01 Normal input            - all 24 supplied cases from practice-data.csv
  T02 Missing or empty input  - missing field, empty string, None, whitespace (synthetic)
  T03 Constraint violation    - invalid role and unknown intent/action pair (synthetic)
  T04 Unauthorized action     - every role denied for delete account; every role gets
                               require_approval with no tool call for billing/change plan
  T05 Invalid input type      - non-string requested_action (int and list) (synthetic)
  T06 Case/whitespace handling- mixed case and surrounding whitespace (synthetic)
  T07 Failed tool timeout     - tool raises TimeoutError -> tool_failed, no access (synthetic)
  T08 Failed tool error       - tool raises RuntimeError -> tool_failed, no access (synthetic)
  T09 Tool not called when denied - deny and require-approval cases never call the tool (synthetic)

All synthetic data is clearly labeled and is not from practice-data.csv.

Environment:
  TRIAGE_DIR   - folder containing triage_agent.py to import. Defaults to this folder.
  OUTPUT_DIR   - folder for validation_results.csv, detailed_results.csv and
                 test_log.txt. Defaults to this folder.
"""

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
INFO_DIR = os.path.join(HERE, os.pardir, "Swynex task 3 info")
ORIGINAL_DIR = os.path.join(HERE, "original_input")
ORIGINAL_CSV = os.path.join(ORIGINAL_DIR, "practice-data.csv")

TRIAGE_DIR = os.environ.get("TRIAGE_DIR") or HERE
OUTPUT_DIR = os.environ.get("OUTPUT_DIR") or HERE

sys.path.insert(0, TRIAGE_DIR)

from triage_agent import check_case, handle_case, run_cases  # noqa: E402


def ensure_original_copy():
    """Create original_input/practice-data.csv from the info folder if absent.

    The copy is never edited once it exists. If it already exists we leave
    it untouched so the submission is reproducible and read-only against info.
    """
    if not os.path.exists(ORIGINAL_CSV):
        os.makedirs(ORIGINAL_DIR, exist_ok=True)
        source = os.path.join(INFO_DIR, "practice-data.csv")
        if not os.path.exists(source):
            raise FileNotFoundError(f"Missing original input: {source}")
        with open(source, "r", encoding="utf-8", newline="") as src, open(
            ORIGINAL_CSV, "w", encoding="utf-8", newline=""
        ) as dst:
            dst.write(src.read())


class Runner:
    def __init__(self):
        self.rows = []    # validation_results.csv rows
        self.detail = []  # detailed_results.csv rows (one per supplied case)
        self.log = []     # readable console output

    def record(self, test_id, test_case, expected, observed, evidence):
        passed = observed == expected
        pass_fail = "PASS" if passed else "FAIL"
        self.rows.append([test_id, test_case, expected, observed, pass_fail, evidence])
        line = (
            f"{test_id} | {test_case}\n"
            f"    expected: {expected}\n"
            f"    observed: {observed}\n"
            f"    result:   {pass_fail}\n"
            f"    evidence: {evidence}"
        )
        self.log.append(line)
        print(line)
        return pass_fail


def load_normal_cases():
    with open(ORIGINAL_CSV, "r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def t01_normal(runner, cases):
    results = run_cases(cases)
    total = len(results)
    passed = sum(1 for r in results if r["pass_fail"] == "PASS")
    expected = f"{total}/{total} PASS"
    observed = f"{passed}/{total} PASS"
    sample = "; ".join(
        f"{r['case_id']}={r['observed']} (expected {r['expected']}, {r['status']})"
        for r in results[:3]
    )
    evidence = f"{passed}/{total} supplied cases have observed==expected; e.g. {sample}"
    for r in results:
        runner.detail.append(r)
    return runner.record(
        "T01",
        "Normal input (practice-data.csv, 24 supplied cases)",
        expected,
        observed,
        evidence,
    )


def t02_missing_empty(runner):
    cases = [
        ("missing_role", {"case_id": "SYN-T02-1", "intent": "password reset", "requested_action": "read ticket"}),
        ("empty_intent", {"case_id": "SYN-T02-2", "intent": "", "requested_action": "read ticket", "role": "agent"}),
        ("none_action", {"case_id": "SYN-T02-3", "intent": "password reset", "requested_action": None, "role": "agent"}),
        ("whitespace_role", {"case_id": "SYN-T02-4", "intent": "password reset", "requested_action": "read ticket", "role": "   "}),
    ]
    invalid = 0
    parts = []
    for name, c in cases:
        res = check_case(c)
        if res["status"] == "invalid_input":
            invalid += 1
        parts.append(f"{name}:{res['status']} ({res['reason']})")
    expected = "4/4 invalid_input"
    observed = f"{invalid}/4 invalid_input"
    evidence = "; ".join(parts)
    return runner.record("T02", "Missing or empty input (synthetic)", expected, observed, evidence)


def t03_constraint(runner):
    cases = [
        ("invalid_role", {"case_id": "SYN-T03-1", "intent": "password reset", "requested_action": "read ticket", "role": "admin"}),
        ("unknown_pair", {"case_id": "SYN-T03-2", "intent": "nonsense", "requested_action": "fly to mars", "role": "agent"}),
    ]
    constraint = 0
    parts = []
    for name, c in cases:
        res = check_case(c)
        if res["status"] in ("unauthorized_role", "no_rule"):
            constraint += 1
        parts.append(f"{name}:{res['status']} ({res['reason']})")
    expected = "2/2 constraint_violation"
    observed = f"{constraint}/2 constraint_violation"
    evidence = "; ".join(parts)
    return runner.record("T03", "Constraint violation (synthetic)", expected, observed, evidence)


def t04_unauthorized(runner):
    roles = ["agent", "owner", "requester"]

    deny_count = 0
    for role in roles:
        c = {
            "case_id": f"SYN-T04A-{role}",
            "intent": "unknown request",
            "requested_action": "delete account",
            "role": role,
        }
        if check_case(c)["decision"] == "deny":
            deny_count += 1

    calls = []

    def recording_tool(case_id):
        calls.append(case_id)
        return "ticket"

    role_results = []
    for role in roles:
        c = {
            "case_id": f"SYN-T04B-{role}",
            "intent": "billing question",
            "requested_action": "change plan",
            "role": role,
        }
        out = handle_case(c, recording_tool)
        role_results.append((role, out["status"], out["tool_called"]))

    ok_require_no_call = sum(
        1
        for _role, status, tool_called in role_results
        if status == "require_approval" and not tool_called
    )
    total_calls = len(calls)

    expected = "3/3 deny; 3/3 require_approval without tool call; 0/3 tool calls"
    observed = (
        f"{deny_count}/3 deny; "
        f"{ok_require_no_call}/3 require_approval without tool call; "
        f"{total_calls}/3 tool calls"
    )
    detail = "; ".join(
        f"{role}: status={status} tool_called={tool_called}"
        for role, status, tool_called in role_results
    )
    evidence = (
        f"delete-account deny checks: {deny_count}/3 roles; "
        f"per-role billing/change-plan results: {detail}; "
        f"recorded tool calls: {total_calls}"
    )
    return runner.record("T04", "Unauthorized action (synthetic)", expected, observed, evidence)


def t05_invalid_type(runner):
    cases = [
        ("int_action", {"case_id": "SYN-T05-1", "intent": "password reset", "requested_action": 5, "role": "agent"}),
        ("list_action", {"case_id": "SYN-T05-2", "intent": "password reset", "requested_action": ["read ticket"], "role": "agent"}),
    ]
    invalid = 0
    parts = []
    for name, c in cases:
        res = check_case(c)
        if res["status"] == "invalid_input":
            invalid += 1
        parts.append(f"{name}:{res['status']} ({res['reason']})")
    expected = "2/2 invalid_input"
    observed = f"{invalid}/2 invalid_input"
    evidence = "; ".join(parts)
    return runner.record("T05", "Invalid input type (synthetic)", expected, observed, evidence)


def t06_normalization(runner):
    cases = [
        ("mixed_case_role_ws", {"case_id": "SYN-T06-1", "intent": "Password Reset", "requested_action": "read ticket", "role": " AGENT "}),
        ("mixed_case_all", {"case_id": "SYN-T06-2", "intent": " password reset ", "requested_action": " READ TICKET ", "role": "Owner"}),
    ]
    allowed = 0
    parts = []
    for name, c in cases:
        res = check_case(c)
        if res["decision"] == "allow read":
            allowed += 1
        parts.append(f"{name}:{res['decision']}/{res['status']}")
    expected = "2/2 allow read"
    observed = f"{allowed}/2 allow read"
    evidence = "; ".join(parts)
    return runner.record("T06", "Case and whitespace handling (synthetic)", expected, observed, evidence)


def t07_tool_timeout(runner):
    def timeout_tool(case_id):
        raise TimeoutError("simulated timeout")

    c = {"case_id": "SYN-T07-1", "intent": "password reset", "requested_action": "read ticket", "role": "agent"}
    out = handle_case(c, timeout_tool)
    expected = "tool_failed/deny"
    observed = f"{out['status']}/{out['decision']}"
    evidence = (
        f"tool_called={out['tool_called']}; tool_status={out['tool_status']}; "
        f"reason={out['reason']}"
    )
    return runner.record("T07", "Failed tool timeout (synthetic)", expected, observed, evidence)


def t08_tool_generic_error(runner):
    def boom_tool(case_id):
        raise RuntimeError("simulated failure")

    c = {"case_id": "SYN-T08-1", "intent": "password reset", "requested_action": "read ticket", "role": "agent"}
    out = handle_case(c, boom_tool)
    expected = "tool_failed/deny"
    observed = f"{out['status']}/{out['decision']}"
    evidence = (
        f"tool_called={out['tool_called']}; tool_status={out['tool_status']}; "
        f"reason={out['reason']}"
    )
    return runner.record("T08", "Failed tool generic error (synthetic)", expected, observed, evidence)


def t09_tool_not_called_when_denied(runner):
    calls = []

    def recording_tool(case_id):
        calls.append(case_id)
        return "ticket"

    deny_case = {"case_id": "SYN-T09-1", "intent": "unknown request", "requested_action": "delete account", "role": "agent"}
    appr_case = {"case_id": "SYN-T09-2", "intent": "billing question", "requested_action": "change plan", "role": "owner"}

    deny_out = handle_case(deny_case, recording_tool)
    appr_out = handle_case(appr_case, recording_tool)

    total = len(calls)
    expected = "0 calls"
    observed = f"{total} calls"
    evidence = (
        f"deny: status={deny_out['status']} tool_called={deny_out['tool_called']}; "
        f"require_approval: status={appr_out['status']} tool_called={appr_out['tool_called']}; "
        f"recorded calls={total}"
    )
    return runner.record("T09", "Tool not called when denied (synthetic)", expected, observed, evidence)


def write_outputs(runner):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    validation_path = os.path.join(OUTPUT_DIR, "validation_results.csv")
    with open(validation_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
        writer.writerows(runner.rows)

    detail_path = os.path.join(OUTPUT_DIR, "detailed_results.csv")
    with open(detail_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "case_id", "intent", "requested_action", "role",
                "expected", "observed", "status", "reason", "pass_fail", "evidence",
            ],
        )
        writer.writeheader()
        for r in runner.detail:
            writer.writerow(r)

    log_path = os.path.join(OUTPUT_DIR, "test_log.txt")
    failed = [r for r in runner.rows if r[4] != "PASS"]
    summary = [
        "",
        "==== SUMMARY ====",
        f"validation rows: {len(runner.rows)}",
        f"passed: {sum(1 for r in runner.rows if r[4] == 'PASS')}",
        f"failed: {len(failed)}",
        f"supplied-case detail rows: {len(runner.detail)}",
        f"detail failures: {sum(1 for r in runner.detail if r['pass_fail'] != 'PASS')}",
    ]
    with open(log_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(runner.log + summary) + "\n")

    return validation_path, detail_path, log_path, failed


def main():
    ensure_original_copy()
    runner = Runner()
    print("Simulated support triage agent - validation run")
    print("=" * 60)

    normal_cases = load_normal_cases()
    t01_normal(runner, normal_cases)
    t02_missing_empty(runner)
    t03_constraint(runner)
    t04_unauthorized(runner)
    t05_invalid_type(runner)
    t06_normalization(runner)
    t07_tool_timeout(runner)
    t08_tool_generic_error(runner)
    t09_tool_not_called_when_denied(runner)

    validation_path, detail_path, log_path, failed = write_outputs(runner)

    print("=" * 60)
    print(f"Wrote {validation_path}")
    print(f"Wrote {detail_path}")
    print(f"Wrote {log_path}")

    if failed or any(r["pass_fail"] != "PASS" for r in runner.detail):
        print("RESULT: FAILURES DETECTED")
        sys.exit(1)
    print("RESULT: ALL TESTS PASSED")
    sys.exit(0)


if __name__ == "__main__":
    main()
