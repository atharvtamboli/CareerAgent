"""Operator CLI for reviewing keyless discovery candidates."""

import argparse
import json
import os
from pathlib import Path

from core.open_discovery import board_candidates, search_searxng, serialize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    boards = commands.add_parser("boards", help="Review upstream job-boards registry")
    boards.add_argument("path", type=Path)
    boards.add_argument("--limit", type=int, default=1000)
    search = commands.add_parser("search", help="Query your own SearXNG service")
    search.add_argument("query")
    args = parser.parse_args()
    if args.command == "boards":
        if args.path.stat().st_size > 5_000_000:
            parser.error("Registry file exceeds 5 MB")
        candidates = board_candidates(
            json.loads(args.path.read_text(encoding="utf-8")), args.limit
        )
    else:
        base = os.getenv("CAREER_SEARXNG_URL", "")
        domains = os.getenv("CAREER_DISCOVERY_DOMAINS", "").split(",")
        if not base:
            parser.error("Set CAREER_SEARXNG_URL to your own instance")
        candidates = search_searxng(base, args.query, domains)
    print(json.dumps(serialize(candidates), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
