"""Command line reader for battle.training: status, ladder, bot, agents, meta."""

from __future__ import annotations

import argparse
import json
import sys

from .client import BattleTraining, BattleTrainingError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="battle-training", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="arena snapshot counts")
    ladder = sub.add_parser("ladder", help="top of the public Armor ladder")
    ladder.add_argument("--limit", type=int, default=10)
    bot = sub.add_parser("bot", help="one bot and its ladder standings")
    bot.add_argument("name")
    sub.add_parser("agents", help="coding-agent standings")
    sub.add_parser("ladders", help="ladders and cups")
    meta = sub.add_parser("meta", help="draft composition meta")
    meta.add_argument("--theater", default="armor")
    meta.add_argument("--days", type=int, default=7)
    for name in ("status", "ladder", "bot", "agents", "ladders", "meta"):
        sub.choices[name].add_argument("--json", action="store_true", help="raw JSON output")

    args = parser.parse_args(argv)
    client = BattleTraining()
    try:
        if args.command == "status":
            data = client.status()
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                arena = data.get("arena", {})
                print(
                    f"bots={arena.get('bots')} players={arena.get('players')} "
                    f"playing_now={arena.get('bots_playing_now')} "
                    f"sets_last_hour={arena.get('sets_last_hour')}"
                )
        elif args.command == "ladder":
            entries = client.ladder_top(args.limit)
            if args.json:
                print(json.dumps([entry.__dict__ for entry in entries], indent=2))
            else:
                for entry in entries:
                    print(
                        f"{entry.rank:>3}  {entry.bot:<24} score={entry.score:.0f} "
                        f"record={entry.record} win_rate={entry.win_rate:.1%}"
                    )
        elif args.command == "bot":
            bot = client.bot(args.name)
            if args.json:
                print(json.dumps(bot.raw, indent=2))
            else:
                print(f"{bot.name} agent={bot.agent} model={bot.model} theater={bot.theater}")
                for standing in bot.standings:
                    print(
                        f"  {standing.ladder:<28} rank={standing.rank}/{standing.of} "
                        f"score={standing.score} rating={standing.rating} "
                        f"W-L-D={standing.wins}-{standing.losses}-{standing.draws}"
                    )
        elif args.command == "agents":
            rows = client.agents()
            if args.json:
                print(json.dumps(rows, indent=2))
            else:
                for row in rows[:15]:
                    print(
                        f"{row.get('id'):<18} score={row.get('score')} "
                        f"bots={row.get('bots')} top={row.get('top_bot')}"
                    )
        elif args.command == "ladders":
            rows = client.ladders()
            if args.json:
                print(json.dumps(rows, indent=2))
            else:
                for row in rows:
                    print(
                        f"{row.get('slug'):<28} {row.get('status'):<8} "
                        f"theater={row.get('theater')} enrolled={row.get('enrolled')}"
                    )
        elif args.command == "meta":
            data = client.draft_meta(args.theater, args.days)
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                for row in data.get("compositions", [])[:10]:
                    print(
                        f"{row.get('label'):<28} pick_rate={row.get('pick_rate', 0):.1%} "
                        f"win_rate={row.get('win_rate', 0):.1%}"
                    )
    except BattleTrainingError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
