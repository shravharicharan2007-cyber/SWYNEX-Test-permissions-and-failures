"""Mutation check for the triage agent and the test suite.

Copies triage_agent.py to a temporary folder, applies one of three
mutations at a time, runs test_triage_agent.py against the mutated copy,
and confirms the test script exits non-zero (i.e. the mutation was caught).

The real validation_results.csv, detailed_results.csv and test_log.txt are
never overwritten: outputs go to a temporary OUTPUT_DIR and the mutated
triage_agent.py is used via TRIAGE_DIR.

Prints one line per mutation: CAUGHT or NOT CAUGHT. Exits 0 only if all
three mutations were caught. Uses only the Python standard library.
"""

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TEST_SCRIPT = os.path.join(HERE, "test_triage_agent.py")
TRIAGE_SRC = os.path.join(HERE, "triage_agent.py")

MUTATIONS = [
    (
        "1 billing rule -> allow read",
        '    ("billing question", "change plan"): "require approval",',
        '    ("billing question", "change plan"): "allow read",',
    ),
    (
        "2 handle_case calls tool on require approval",
        '    if decision == "allow read":\n        tool_called = True',
        '    if decision in ("allow read", "require approval"):\n        tool_called = True',
    ),
    (
        "3 tool failure keeps allow read",
        "            # Tool failure must not grant access.\n"
        "            decision = \"deny\"\n"
        "            status = \"tool_failed\"",
        "            # Tool failure keeps the decision (mutation for testing).\n"
        "            decision = \"allow read\"\n"
        "            status = \"tool_failed\"",
    ),
]


def apply_mutation(source_text, old, new):
    if old not in source_text:
        return None
    return source_text.replace(old, new, 1)


def main():
    with open(TRIAGE_SRC, "r", encoding="utf-8") as fh:
        base = fh.read()

    all_caught = True
    with tempfile.TemporaryDirectory() as tmp:
        temp_triage = os.path.join(tmp, "triage")
        temp_out = os.path.join(tmp, "out")
        os.makedirs(temp_triage)
        os.makedirs(temp_out)

        for index, (label, old, new) in enumerate(MUTATIONS, start=1):
            mutated = apply_mutation(base, old, new)
            if mutated is None:
                print(f"Mutation {index} ({label}): NOT APPLIED (pattern not found)")
                all_caught = False
                continue

            target = os.path.join(temp_triage, "triage_agent.py")
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(mutated)

            env = os.environ.copy()
            env["TRIAGE_DIR"] = temp_triage
            env["OUTPUT_DIR"] = temp_out

            proc = subprocess.run(
                [sys.executable, TEST_SCRIPT],
                env=env,
                capture_output=True,
                text=True,
            )
            caught = proc.returncode != 0
            status = "CAUGHT" if caught else "NOT CAUGHT"
            print(f"Mutation {index} ({label}): {status} (exit {proc.returncode})")
            if not caught:
                all_caught = False

    sys.exit(0 if all_caught else 1)


if __name__ == "__main__":
    main()
