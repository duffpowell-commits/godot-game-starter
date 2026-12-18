#!/usr/bin/env python3
"""H0 proof Stop hook: write one log line every time Claude finishes a turn. Never blocks.

Line goes to ~/.studio-hooks/h0.log and, as a systemMessage, into the thread itself so Duff can
see it on his phone without opening a file.
"""
import json, os, sys, time


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    line = "studio-hooks H0 Stop log: %s session %s cwd %s" % (stamp, data.get("session_id", "?"), data.get("cwd", os.getcwd()))
    try:
        d = os.path.join(os.path.expanduser("~"), ".studio-hooks")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "h0.log"), "a") as f:
            f.write(line + "\n")
    except OSError:
        pass
    print(json.dumps({"systemMessage": line}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
