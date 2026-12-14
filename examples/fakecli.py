from __future__ import annotations

import argparse
import sys
import time


def main() -> int:
    parser = argparse.ArgumentParser(prog="fakecli")
    parser.add_argument("command")
    parser.add_argument("values", nargs=argparse.REMAINDER)
    args = parser.parse_args()

    if args.command == "echo":
        print("ARGS=" + repr(args.values))
        return 0
    if args.command == "list":
        print('{"items":[{"id":"demo-1","name":"Demo"}]}')
        return 0
    if args.command == "create":
        if "--name" not in args.values:
            print("missing --name", file=sys.stderr)
            return 2
        index = args.values.index("--name")
        try:
            name = args.values[index + 1]
        except IndexError:
            print("missing value for --name", file=sys.stderr)
            return 2
        print('{"created":true,"name":' + repr(name).replace("'", '"') + "}")
        return 0
    if args.command == "fail":
        print("intentional failure", file=sys.stderr)
        return 3
    if args.command == "sleep":
        time.sleep(float(args.values[0]))
        print("awake")
        return 0
    print("unknown command", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
