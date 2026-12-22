"""Command line: python -m sretools <command>"""

import argparse
import sys

from .common import ToolkitError


def cmd_build(args):
    from .build import build

    changed, removed = build()
    for path in changed:
        print(f"wrote   dist/{path}")
    for path in removed:
        print(f"removed dist/{path}")
    print(f"dist/ is up to date ({len(changed)} written, {len(removed)} removed)")


def cmd_check(args):
    from .check import check

    return check(require_tools=args.require_tools)


def cmd_audit(args):
    from .live import audit

    return audit(args.url, args.all)


def cmd_cardinality(args):
    from .live import cardinality

    return cardinality(args.url, args.top)


def cmd_noise(args):
    from .live import noise

    return noise(args.url, args.days, args.top)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m sretools", description="Build, check and diagnose the SRE toolkit.")
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser("build", help="generate dist/ from rules/, slo/ and dashboards/")
    p.set_defaults(run=cmd_build)

    p = commands.add_parser("check", help="lint everything and run the rule tests")
    p.add_argument("--require-tools", action="store_true", help="fail if promtool or amtool is missing (for CI)")
    p.set_defaults(run=cmd_check)

    def live(name, help_text, run):
        p = commands.add_parser(name, help=help_text)
        p.add_argument("--url", default="http://127.0.0.1:9090",
                       help="Prometheus URL (default: %(default)s). Set PROMETHEUS_TOKEN for a bearer token")
        p.set_defaults(run=run)
        return p

    p = live("audit", "find alerts and panels that have no data in your Prometheus", cmd_audit)
    p.add_argument("--all", action="store_true", help="also list selectors that may be empty for good reasons")
    p = live("cardinality", "show which metrics and labels use the most series", cmd_cardinality)
    p.add_argument("--top", type=int, default=10)
    p = live("noise", "rank alerts by how often and how long they fire", cmd_noise)
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--top", type=int, default=20)

    args = parser.parse_args(argv)
    try:
        return args.run(args) or 0
    except ToolkitError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
