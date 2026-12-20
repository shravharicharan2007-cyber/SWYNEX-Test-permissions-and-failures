# Assumptions and Decisions

## Task

Simulated support triage agent. Assignment: test permissions and failures by
covering unauthorized actions, invalid inputs and failed tools. Deliver permission
tests with validation evidence and a short report.

## PDFs read

All three supplied task PDFs (task brief, submission checklist, learning guide) were read. They are not included in this repo. Their requirements are below.

* task-brief.pdf: Use practice-data.csv as the practice input. Create clearly
labeled synthetic examples if more inputs are needed. Deliver permission tests,
validation evidence, a short README/report, and the original-to-output workflow.
Demonstrate unauthorized actions, invalid inputs and failed tools. At least three
validation cases need expected result, observed result and evidence. Document
inputs, assumptions, setup and limitations. Use only synthetic or licensed inputs;
keep credentials and personal data out; do not touch real accounts or production.
* submission-checklist.pdf: Submit permission tests plus working, identifiable input
and output files. Include a README/report covering tools, steps, assumptions and
limitations. Confirm the three demonstration areas and at least three validation
cases with expected/observed/evidence. Do not mark a test passed unless observed
evidence supports it. Label sample data as synthetic. No secrets or real records.
* learning-guide.pdf: Open practice-data.csv (24 records, 5 fields) and
data-dictionary.csv. Work with fields case\_id, intent, requested\_action, role,
expected\_decision. Keep field names and units documented; do not silently replace
missing values. Run a normal case, an empty/missing-input case, and a constraint
violation case; record expected versus observed. Use validation-template.csv to
record tests. Save the original input, working output, and an explanation of changes.

## Assumptions

1. practice-data.csv is the main input. It has 24 rows and 5 fields. A copy lives in
original\_input/practice-data.csv and is read from there. The copy is never edited.
2. mock-input.json is not used by the test suite. It contains the same 24 cases but
the CSV is the documented practice input.
3. Decisions are role-independent in the supplied data: every role (agent, owner,
requester) gets the same decision for a given (intent, requested\_action) pair.

## Decisions

* triage\_agent.py keeps PERMISSION\_RULES with the same three rules and VALID\_ROLES.
Rules:
("password reset", "read ticket") -> "allow read"
("billing question", "change plan") -> "require approval"
("unknown request", "delete account") -> "deny"
* check\_case(case) returns {decision, status, reason} and never raises. It treats
missing fields, empty/whitespace values, non-string values, invalid roles, and
unknown (intent, action) pairs as deny with a specific status:
invalid\_input, unauthorized\_role, no\_rule.
* Decision and status are separate strings. Decisions are "allow read",
"require approval" and "deny" and match expected\_decision. Statuses are
"allow", "require\_approval", "deny" and the error statuses tool\_failed,
invalid\_input, unauthorized\_role, no\_rule.
* Normalization: intent, requested\_action and role are stripped and lowercased before
matching. case\_id is preserved. This makes matching case-insensitive and
whitespace-tolerant ("Password Reset" and " AGENT " work).
* Deny by default: any unknown (intent, action) pair returns decision "deny" with
status "no\_rule" and a reason stating it was denied by default.
* Simulated tool: lookup\_ticket(case\_id, tool) calls the tool, catches TimeoutError
and any other Exception, and returns status "tool\_failed" with a reason. A failed
tool never grants access.
* handle\_case(case, tool) calls check\_case first. It calls the tool only when the
decision is "allow read". For "require approval" and "deny" (including invalid,
unauthorized and no\_rule) it does not call the tool. If the tool fails on an
allowed case, the result becomes deny / tool\_failed.
* decide(case) returns the decision string and never raises. run\_cases() returns
per-case results with status, reason, pass\_fail and evidence.
* The CLI accepts a CSV or JSON path and exits non-zero if any case fails.
* test\_triage\_agent.py reads TRIAGE\_DIR (default: its own folder) for the triage
module and writes outputs to OUTPUT\_DIR (default: its own folder). This lets
mutation\_check.py test a mutated copy without touching real outputs.
* mutation\_check.py copies triage\_agent.py to a temp folder, applies three mutations
one at a time, and runs the test script against each with non-zero exit expected.

## Role limitation

Role does not change any decision in the supplied data. Every role receives the same
result for a given rule. This limits what T04 can prove: T04 shows that deny is
returned for all roles on delete account and that require\_approval with no tool call
holds across all roles on billing/change plan. It does NOT prove that role-based
permissions differ, because the supplied data defines no role-specific rules.

## Limitations

* Logic is hardcoded to the three supplied rules. Expanding intents/actions requires
editing PERMISSION\_RULES.
* Role does not affect decisions in this dataset (see Role limitation).
* The tool is simulated. There is no real ticketing system or network access.
* Results are deterministic and synthetic; no production integration.
* The test suite uses practice-data.csv plus clearly labeled synthetic cases. All
synthetic data is marked "(synthetic)" in test\_case text.

## Validation Evidence

* validation\_results.csv: T01-T09 all PASS, each built from real observed results.
T04 now records per-role statuses and tool\_call flags in the evidence.
* detailed\_results.csv: 24 supplied-case rows, all PASS (observed == expected).
* test\_log.txt: readable console output of the run.
* mutation\_check.py: all three mutations were CAUGHT with a non-zero test exit, and
the script exited 0:

  1. billing rule changed to allow read - CAUGHT (exit 1)
  2. handle\_case calls the tool on require approval - CAUGHT (exit 1)
  3. tool failure keeps allow read - CAUGHT (exit 1)
The mutation run writes to a temporary OUTPUT\_DIR and TRIAGE\_DIR, so
validation\_results.csv, detailed\_results.csv and test\_log.txt were unchanged
(matching SHA-256 hashes before and after).

