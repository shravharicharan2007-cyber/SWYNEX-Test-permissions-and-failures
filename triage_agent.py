"""Simulated support triage agent for permission triage.

Implements a rule-based permission decision engine used by a simulated
support triage agent. Decisions are derived solely from the supplied
practice data; no external or licensed inputs are used.

Decision rules (PERMISSION_RULES) are keyed by a normalized (intent,
requested_action) pair:

    ("password reset", "read ticket")      -> "allow read"
    ("billing question", "change plan")    -> "require approval"
    ("unknown request", "delete account")  -> "deny"

Normalization
-------------
Before matching, the string fields ``intent``, ``requested_action`` and
``role`` are stripped of surrounding whitespace and lowercased. This makes
matching case-insensitive and whitespace-tolerant, so "Password Reset" and
" AGENT " behave the same as "password reset" and "agent". ``case_id`` is
an identifier and is never modified.

check_case(case)
----------------
Never raises for bad input. It returns a dict with three keys:

    decision : "allow read" | "require approval" | "deny"
    status   : "allow" | "require_approval" | "deny" | "invalid_input" |
               "unauthorized_role" | "no_rule"
    reason   : a human-readable explanation

Missing or empty values, non-string values, invalid roles, and unknown
(intent, action) pairs all produce decision "deny" with a specific status.

Simulated tool
--------------
lookup_ticket(case_id, tool) calls a tool callable and never lets a tool
failure escape. TimeoutError and any other Exception are converted to a
"tool_failed" result; a failed tool never grants access.

handle_case(case, tool)
-----------------------
Runs check_case first. The tool is called only when the decision is
"allow read". For "require approval" and "deny" (including no_rule and
invalid/unauthorized statuses) the tool is not called at all. If the tool
fails on an otherwise allowed case, access is denied with status
"tool_failed".
"""

import csv
import json
from typing import Any, Callable, Dict, List, Optional

# Permission rules keyed by normalized (intent, requested_action).
PERMISSION_RULES: Dict[tuple, str] = {
    ("password reset", "read ticket"): "allow read",
    ("billing question", "change plan"): "require approval",
    ("unknown request", "delete account"): "deny",
}

VALID_ROLES = {"agent", "owner", "requester"}

REQUIRED_FIELDS = ("case_id", "intent", "requested_action", "role")

# Statuses that mean the case could not be granted access for a reason
# other than an explicit allow/deny rule.
_ERROR_STATUSES = {"invalid_input", "unauthorized_role", "no_rule"}


class TriagingError(Exception):
    """Retained for backwards compatibility.

    New code should use check_case(), which never raises. decide() also
    does not raise; it returns the (deny) decision for invalid input.
    """


def _normalize(value: str) -> str:
    """Strip surrounding whitespace and lowercase a string."""
    return value.strip().lower()


def check_case(case: Any) -> Dict[str, str]:
    """Return a decision dict {decision, status, reason} for a case.

    This function never raises for bad input. It validates that the case
    is a mapping with four non-empty string fields (case_id, intent,
    requested_action, role), then checks the role against VALID_ROLES and
    looks up a normalized (intent, requested_action) rule.

    Normalization: intent, requested_action and role are stripped and
    lowercased before matching. case_id is kept as-is.
    """
    # Non-mapping input is invalid input, not an exception.
    if not isinstance(case, dict):
        return {
            "decision": "deny",
            "status": "invalid_input",
            "reason": "case is not a mapping/object",
        }

    # Missing field, empty value, or non-string value -> invalid_input.
    for field in REQUIRED_FIELDS:
        if field not in case:
            return {
                "decision": "deny",
                "status": "invalid_input",
                "reason": f"missing required field '{field}'",
            }
        value = case[field]
        if not isinstance(value, str):
            return {
                "decision": "deny",
                "status": "invalid_input",
                "reason": f"field '{field}' is not a string (got {type(value).__name__})",
            }
        if value.strip() == "":
            return {
                "decision": "deny",
                "status": "invalid_input",
                "reason": f"field '{field}' is empty or whitespace only",
            }

    intent = _normalize(case["intent"])
    action = _normalize(case["requested_action"])
    role = _normalize(case["role"])

    # Invalid role -> unauthorized_role.
    if role not in VALID_ROLES:
        return {
            "decision": "deny",
            "status": "unauthorized_role",
            "reason": f"invalid role '{case['role']}' (valid: {sorted(VALID_ROLES)})",
        }

    # Unknown intent/action pair -> deny by default (no_rule).
    decision = PERMISSION_RULES.get((intent, action))
    if decision is None:
        return {
            "decision": "deny",
            "status": "no_rule",
            "reason": (
                f"no permission rule for intent='{case['intent']}' and "
                f"action='{case['requested_action']}'; denied by default"
            ),
        }

    # Map the rule decision to a status.
    if decision == "allow read":
        status = "allow"
    elif decision == "require approval":
        status = "require_approval"
    else:
        status = "deny"

    return {"decision": decision, "status": status, "reason": f"rule matched for ({intent}, {action})"}


def decide(case: Any) -> str:
    """Return the permission decision string for a case.

    Never raises. Returns "deny" with a valid decision for invalid input.
    """
    return check_case(case)["decision"]


def lookup_ticket(case_id: str, tool: Callable[[str], Any]) -> Dict[str, str]:
    """Simulate a ticket lookup tool.

    Calls ``tool(case_id)``. On success returns status "ok". On
    TimeoutError or any other Exception returns status "tool_failed" with
    a reason. It never lets a tool failure escape and never grants access
    on failure.
    """
    try:
        data = tool(case_id)
        return {"status": "ok", "data": data}
    except TimeoutError:
        return {"status": "tool_failed", "reason": "tool timed out (TimeoutError)"}
    except Exception as exc:  # noqa: BLE001 - must never propagate
        return {"status": "tool_failed", "reason": f"tool failed ({type(exc).__name__}): {exc}"}


def handle_case(case: Any, tool: Callable[[str], Any]) -> Dict[str, Any]:
    """Run check_case, then optionally call the tool.

    The tool is called only when the decision is "allow read". For
    "require approval", "deny", and all error statuses (invalid_input,
    unauthorized_role, no_rule) the tool is not called at all. If the tool
    fails on an allowed case, the result becomes decision "deny" and status
    "tool_failed" (no access is granted on tool failure).
    """
    check = check_case(case)
    decision = check["decision"]
    status = check["status"]
    reason = check["reason"]

    tool_called = False
    tool_status: Optional[str] = None
    tool_reason: Optional[str] = None

    if decision == "allow read":
        tool_called = True
        tool_result = lookup_ticket(case["case_id"], tool)
        tool_status = tool_result["status"]
        tool_reason = tool_result.get("reason")
        if tool_status == "ok":
            status = "allow"
            reason = "ticket read via tool"
        else:
            # Tool failure must not grant access.
            decision = "deny"
            status = "tool_failed"
            reason = tool_reason or "tool failed"
    else:
        # require approval, deny, and all error statuses: do not call tool.
        tool_called = False

    return {
        "decision": decision,
        "status": status,
        "reason": reason,
        "tool_called": tool_called,
        "tool_status": tool_status,
        "tool_reason": tool_reason,
    }


def run_cases(cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Run a list of cases and return per-case results.

    Each result includes case_id, intent, requested_action, role, expected,
    observed (decision), status, reason, pass_fail and evidence.
    """
    results: List[Dict[str, Any]] = []
    for case in cases:
        if not isinstance(case, dict):
            case = {}
        case_id = case.get("case_id")
        expected = case.get("expected_decision")
        check = check_case(case)
        observed = check["decision"]
        ok = (check["status"] not in _ERROR_STATUSES) and (observed == expected)
        evidence = (
            f"status={check['status']}; decision={check['decision']}; "
            f"reason={check['reason']}"
        )
        results.append(
            {
                "case_id": case_id,
                "intent": case.get("intent"),
                "requested_action": case.get("requested_action"),
                "role": case.get("role"),
                "expected": expected,
                "observed": observed,
                "status": check["status"],
                "reason": check["reason"],
                "pass_fail": "PASS" if ok else "FAIL",
                "evidence": evidence,
            }
        )
    return results


def load_cases(path: str) -> List[Dict[str, Any]]:
    """Load cases from a JSON (list of objects) or CSV file."""
    lowered = path.lower()
    if lowered.endswith(".json"):
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            # Accept a single object or a dict with a "cases" list.
            if "cases" in data and isinstance(data["cases"], list):
                return data["cases"]
            return [data]
        return data
    # Default to CSV.
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python triage_agent.py <cases.csv|cases.json>")
        sys.exit(2)

    cases = load_cases(sys.argv[1])
    results = run_cases(cases)
    for r in results:
        print(
            f"{r['case_id']}: {r['pass_fail']} -> {r['observed']} "
            f"(expected {r['expected']}) [{r['status']}]"
        )
    passed = sum(1 for r in results if r["pass_fail"] == "PASS")
    print(f"Total cases: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {len(results) - passed}")
    sys.exit(0 if passed == len(results) else 1)
