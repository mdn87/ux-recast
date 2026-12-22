"""Repaired 'after' CLI fixture for ux-recast Phase 1 (#9).

Task-oriented subcommands, clean piped stdout with zero control bytes,
non-blocking piped triage summary, non-zero exit codes, and actionable stderr
recovery hints without raw tracebacks.
"""
import argparse
import sys

# Sentinel that must never appear in walkthrough packets, prompts, or comparison HTML.
_INTERNAL_SENTINEL = "UXR_SOURCE_SENTINEL_CLI_9"

ITEMS = [
    {"id": "T-101", "priority": "urgent", "title": "Rotate expired TLS cert"},
    {"id": "T-102", "priority": "normal", "title": "Archive old logs"},
    {"id": "T-103", "priority": "urgent", "title": "Fix backup verification alert"},
]
PRIORITIES = ("urgent", "normal", "low")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="triage",
        description="Inspect and triage pending queue items.",
        epilog="Examples:\n  triage list --priority urgent\n  triage next",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")
    list_p = sub.add_parser("list", help="List queue items, optionally filtered by priority.")
    list_p.add_argument("--priority", default=None, help="Filter by priority: urgent, normal, or low.")
    sub.add_parser("next", help="Show the next urgent item without blocking on stdin.")

    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help(sys.stderr)
        return 2

    if args.command == "list":
        if args.priority is not None and args.priority not in PRIORITIES:
            sys.stderr.write(
                f"Error: unknown priority {args.priority!r}. "
                f"Choose one of: {', '.join(PRIORITIES)}.\n"
                "Hint: run `triage list --priority urgent`.\n"
            )
            return 2
        matched = [
            item for item in ITEMS
            if args.priority is None or item["priority"] == args.priority
        ]
        for item in matched:
            sys.stdout.write(f"{item['id']}  [{item['priority']}]  {item['title']}\n")
        return 0

    if args.command == "next":
        urgent = [item for item in ITEMS if item["priority"] == "urgent"]
        if not urgent:
            sys.stdout.write("No urgent items pending.\n")
            return 0
        first = urgent[0]
        sys.stdout.write(f"Next urgent item: {first['id']} — {first['title']}\n")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
