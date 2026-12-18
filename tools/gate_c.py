"""Check PR milestone claims against the event's exact Git range."""
import json
import os
import re
import subprocess
import sys

MARKER = re.compile(r"\b(?:m(?:ilestone)?[ -]?([0-9]+)|(checkpoint|candidate))\b", re.I)


def markers(text):
    numbers, stages = set(), set()
    for number, stage in MARKER.findall(text.replace("_", " ")):
        if number:
            numbers.add(int(number))
        else:
            stages.add(stage.lower())
    stage = "candidate" if "candidate" in stages else next(iter(stages), None)
    return (f"M{max(numbers)}" if numbers else None, stage)


def git(*args):
    return subprocess.check_output(["git", *args]).decode(errors="replace")


def check(pr):
    claims = {field: markers(pr[field] or "") for field in ("title", "body")}
    if not any(any(pair) for pair in claims.values()):
        return 0

    base, head = pr["base"]["sha"], pr["head"]["sha"]
    subjects = git("log", "--format=%s", f"{base}..{head}", "--")
    paths = git("diff", "--name-only", "-z", f"{base}...{head}", "--")
    delivered = markers(subjects + "\n" + paths)
    for field, pair in claims.items():
        for claim, actual in zip(pair, delivered):
            if claim and actual and claim != actual:
                print(f"::error::Gate C blocked: PR {field} claimed {claim}, "
                      f"branch delivered {actual}. Update the PR or correct its scope.")
                return 1
    print("GATE C PASS: no conflicting milestone evidence")
    return 0


if __name__ == "__main__":
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as event:
        sys.exit(check(json.load(event)["pull_request"]))
