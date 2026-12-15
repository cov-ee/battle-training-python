"""Print the arena snapshot and the top of the public ladder."""

from battle_training import BattleTraining


def main() -> None:
    client = BattleTraining()
    arena = client.status()["arena"]
    print(f"{arena['bots']} bots, {arena['bots_playing_now']} playing now")
    for entry in client.ladder_top(5):
        print(f"#{entry.rank} {entry.bot} score={entry.score:.0f} record={entry.record}")


if __name__ == "__main__":
    main()
