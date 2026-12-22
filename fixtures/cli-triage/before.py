"""Broken 'before' CLI fixture for ux-recast Phase 1 (#9).

Demonstrates common CLI UX failures:
- opaque single-letter flags (-m, -p)
- leaked carriage-return spinner & ANSI color in piped stdout
- raw traceback with exit code 0 on invalid input
- blocking hang when piped in interactive mode
"""
import sys
import time
import traceback

# Sentinel that must never appear in walkthrough packets, prompts, or comparison HTML.
_INTERNAL_SENTINEL = "UXR_SOURCE_SENTINEL_CLI_9"

ITEMS = [
    {"id": "T-101", "priority": "urgent", "title": "Rotate expired TLS cert"},
    {"id": "T-102", "priority": "normal", "title": "Archive old logs"},
    {"id": "T-103", "priority": "urgent", "title": "Fix backup verification alert"},
]


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    mode = None
    prio = None
    i = 0
    while i < len(args):
        if args[i] == "-m" and i + 1 < len(args):
            mode = args[i + 1]
            i += 2
        elif args[i] == "-p" and i + 1 < len(args):
            prio = args[i + 1]
            i += 2
        elif args[i] in ("-h", "--help"):
            print("usage: tool -m <l|t> [-p <u|n>]")
            return 0
        else:
            i += 1

    if mode == "t":
        # Broken interactive hang when stdin is a closed pipe.
        time.sleep(10)
        return 0

    if mode == "l":
        if prio is not None and prio not in ("u", "n"):
            try:
                raise ValueError(f"bad -p {prio!r}")
            except ValueError:
                traceback.print_exc(file=sys.stderr)
                return 0  # Bug: exits 0 on error!
        # Bug: leaks \r spinner and ANSI color into non-TTY pipe.
        sys.stdout.write("\rLoading...\r\x1b[32mOK\x1b[0m\n")
        for item in ITEMS:
            if prio == "u" and item["priority"] != "urgent":
                continue
            if prio == "n" and item["priority"] != "normal":
                continue
            sys.stdout.write(f"{item['id']}\t{item['priority']}\t{item['title']}\n")
        return 0

    print("err")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
