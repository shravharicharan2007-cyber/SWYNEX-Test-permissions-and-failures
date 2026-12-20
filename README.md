# Simulated Support Triage Agent Permission Tests

## Purpose
This project tests permissions and failures for a simulated support triage agent.
The tests cover unauthorized actions, invalid inputs, and failed tools.
All data is synthetic. There are no credentials, real accounts, or real tickets.

## Folder layout
- triage_agent.py holds the decision engine, check_case, handle_case, lookup_ticket, and the CLI.
- test_triage_agent.py holds validation tests T01 to T09, writes the outputs, and sets the exit code.
- mutation_check.py applies three mutations and confirms the tests catch each one.
- original_input/practice-data.csv is the read-only copy of the supplied practice input (24 rows).
- validation_results.csv has summary rows T01 to T09 with expected, observed, pass/fail, and evidence.
- detailed_results.csv has one row per supplied case (24 rows) with status, reason, and evidence.
- test_log.txt is the readable console output of the last run.
- ASSUMPTIONS_AND_DECISIONS.md lists assumptions, decisions, and limitations.
- .gitignore ignores __pycache__.

## Setup
This project uses only the Python 3 standard library. No packages to install.

Clone the repo and move into the folder.

    git clone https://github.com/shravharicharan2007-cyber/SWYNEX-Test-permissions-and-failures.git
    cd SWYNEX-Test-permissions-and-failures

The input file original_input/practice-data.csv is already included. Do not edit it.
If your system uses python3 or py instead of python, use that name in the commands below.

## Run the tests
Exact command.

    python test_triage_agent.py

The script prints the run and writes validation_results.csv, detailed_results.csv, and test_log.txt.
It exits 0 when all tests pass and non-zero when any test fails.

Optional CLI on the agent directly (CSV or JSON input).

    python triage_agent.py original_input/practice-data.csv

## Decision and status mapping
Each rule returns a decision string and a status string.
Decision strings are kept exactly as they appear in the data (expected_decision).
Status values describe the outcome and are different strings.

| Decision | Status | Meaning |
| --- | --- | --- |
| allow read | allow | Tool called, access granted |
| require approval | require_approval | Needs approval, tool not called |
| deny | deny | Explicit deny rule, tool not called |

Other statuses all come with the decision "deny".
- invalid_input means a field is missing, empty, or not a string.
- unauthorized_role means the role is not agent, owner, or requester.
- no_rule means the intent and action pair is unknown, so it is denied by default.
- tool_failed means the tool raised an error on an allowed case, so access is denied.

## Original-to-output workflow (in order)
1. Original input is original_input/practice-data.csv, a copy of the supplied practice file with 24 rows.
2. triage_agent.py implements the rules, check_case, lookup_ticket, handle_case, and the CLI.
3. test_triage_agent.py reads original_input/practice-data.csv, runs T01 to T09 with real observations, and writes the outputs.
4. The test run produces these outputs.
   - validation_results.csv (T01 to T09 summary)
   - detailed_results.csv (one row per supplied case)
   - test_log.txt (console output)

## What each test proves
- T01 Normal input. All 24 supplied cases have observed equal to expected.
- T02 Missing or empty input. A missing field, empty string, None, and whitespace-only value are all invalid_input (synthetic).
- T03 Constraint violation. An invalid role is unauthorized_role and an unknown intent and action pair is no_rule, denied by default (synthetic).
- T04 Unauthorized action. Every role is denied for delete account. Every role gets require_approval with no tool call for billing and change plan (synthetic).
- T05 Invalid input type. A non-string requested_action (int and list) is invalid_input and does not crash (synthetic).
- T06 Case and whitespace handling. Mixed case and surrounding whitespace still allow the documented read (synthetic).
- T07 Failed tool timeout. A tool that raises TimeoutError gives tool_failed and deny, with no access (synthetic).
- T08 Failed tool generic error. A tool that raises RuntimeError gives tool_failed and deny, with no access (synthetic).
- T09 Tool not called when denied. Deny and require-approval cases never call the tool (synthetic).

## Checking the exit code
Run the tests and print the exit code.

    python test_triage_agent.py; echo $?

On Windows PowerShell the check is below.

    python test_triage_agent.py; echo $LASTEXITCODE

0 means all tests passed. 1 means at least one test failed.

## Mutation check
mutation_check.py copies triage_agent.py to a temporary folder.
It applies three mutations one at a time and runs the test script against each mutated copy.
It uses TRIAGE_DIR to point at the mutated module and OUTPUT_DIR for temporary outputs.
This means the real CSV and log files are not overwritten.
It prints one line per mutation and exits 0 only if all three were caught.

Run it with the command below.

    python mutation_check.py

Expected result is that each mutation prints CAUGHT with a non-zero exit, and the script exits 0.

## Notes
- Every validation row is built from real observed results. A row passes only when observed equals expected. No test is marked passed without evidence.
- The task requirements came from the three supplied task PDFs. These PDFs are not included in this repo. Their requirements are listed in ASSUMPTIONS_AND_DECISIONS.md.

## Limitations
- Role does not change decisions in the supplied data. So T04 cannot prove role-based differences. It only shows that deny and require-approval behavior holds across roles.
- Logic is limited to three hardcoded rules.
- The tool is simulated. There are no real ticketing or network calls.