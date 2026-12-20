# Simulated Support Triage Agent - Permission Tests

## Purpose
Test permissions and failures for a simulated support triage agent. The tests
cover unauthorized actions, invalid inputs, and failed tools. All data is synthetic.
There are no credentials, real accounts, or real tickets.

## Folder layout
- triage_agent.py - decision engine, check_case, handle_case, lookup_ticket, CLI.
- test_triage_agent.py - validation tests T01-T09, writes outputs, exit codes.
- mutation_check.py - applies three mutations and confirms the tests catch each.
- original_input/practice-data.csv - read-only working copy of the supplied practice input (24 rows).
- validation_results.csv - summary rows T01-T09 with expected, observed, pass/fail, evidence.
- detailed_results.csv - one row per supplied case (24 rows) with status, reason, evidence.
- test_log.txt - readable console output of the last run.
- ASSUMPTIONS_AND_DECISIONS.md - assumptions, decisions, limitations.
- .gitignore - ignores __pycache__.

## Setup
Uses only the Python 3 standard library. No third-party packages.
From this folder, ensure original_input/practice-data.csv exists. If missing, the
test script copies it from the read-only info folder on first run and never edits it.

## Run the tests
Exact command:
    python test_triage_agent.py

The script prints the run, writes validation_results.csv, detailed_results.csv and
test_log.txt, and exits 0 when all tests pass or non-zero when any test fails.

Optional CLI on the agent directly (CSV or JSON):
    python triage_agent.py original_input/practice-data.csv
    python triage_agent.py "../Swynex task 3 info/mock-input.json"

The quotes around the JSON path are needed because the folder name has spaces.
Without quotes the shell splits the path and the file is not found.

## Decision and status mapping
Each rule returns a decision string and a status string. Decision strings are kept
exactly as they appear in the data (expected_decision). Status values describe the
outcome and are different strings.

| Decision | Status | Meaning |
| --- | --- | --- |
| allow read | allow | Tool called, access granted |
| require approval | require_approval | Needs approval; tool not called |
| deny | deny | Explicit deny rule; tool not called |

Other statuses (all with decision "deny"):
- invalid_input - missing, empty, or non-string field.
- unauthorized_role - role is not agent, owner, or requester.
- no_rule - unknown intent/action pair; denied by default.
- tool_failed - an allowed case's tool raised an error; access is denied.

## Original-to-output workflow (in order)
1. Original input: original_input/practice-data.csv (copy of the supplied practice file, 24 rows).
2. triage_agent.py: implements the rules, check_case, lookup_ticket, handle_case, and the CLI.
3. test_triage_agent.py: reads original_input/practice-data.csv, runs T01-T09 with real
   observations, and writes the outputs.
4. Outputs produced by the test run:
   - validation_results.csv (T01-T09 summary)
   - detailed_results.csv (one row per supplied case)
   - test_log.txt (console output)

## What each test proves
- T01 Normal input: all 24 supplied cases have observed == expected.
- T02 Missing or empty input: missing field, empty string, None, and whitespace-only
  values are invalid_input (synthetic).
- T03 Constraint violation: invalid role is unauthorized_role and an unknown
  intent/action pair is no_rule (denied by default) (synthetic).
- T04 Unauthorized action: every role is denied for delete account, and every role
  gets require_approval with no tool call for billing/change plan (synthetic).
- T05 Invalid input type: non-string requested_action (int and list) is invalid_input
  and does not crash (synthetic).
- T06 Case and whitespace handling: mixed case and surrounding whitespace still allow
  the documented read (synthetic).
- T07 Failed tool timeout: a TimeoutError tool yields tool_failed and deny, no access
  (synthetic).
- T08 Failed tool generic error: a RuntimeError tool yields tool_failed and deny, no
  access (synthetic).
- T09 Tool not called when denied: deny and require-approval cases never call the tool
  (synthetic).

## Checking the exit code
Run the tests and print the exit code:
    python test_triage_agent.py; echo $?

On Windows PowerShell the check is:
    python test_triage_agent.py; echo $LASTEXITCODE

0 means all tests passed. 1 means at least one test failed.

## Mutation check
mutation_check.py copies triage_agent.py to a temporary folder, applies three
mutations one at a time, and runs the test script against each mutated copy. It
uses TRIAGE_DIR to point at the mutated module and OUTPUT_DIR for temporary outputs,
so the real CSV and log files are not overwritten. It prints one line per mutation
and exits 0 only if all three were caught.

Run it with:
    python mutation_check.py

Expected result: each mutation prints CAUGHT with a non-zero exit, and the script
exits 0.

## Notes
- Every validation row is built from real observed results. A row passes only when
  observed equals expected. No test is marked passed without evidence.
- The three PDFs in the info folder were read; their requirements are listed in
  ASSUMPTIONS_AND_DECISIONS.md.

## Limitations
- Role does not change decisions in the supplied data, so T04 cannot prove role-based
  differences, only that deny/require-approval behavior holds across roles.
- Logic is limited to three hardcoded rules.
- The tool is simulated; no real ticketing or network calls.
