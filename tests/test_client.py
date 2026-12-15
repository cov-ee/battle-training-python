import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle_training import BattleTraining, BattleTrainingError, leaderboard_score
from battle_training.client import LadderEntry

STATUS = {
    "arena": {"bots": 1245, "players": 1073, "bots_playing_now": 140, "sets_last_hour": 1081},
    "ladder": {
        "top": [
            {"rank": 1, "bot": "hiii", "score": 2074, "record": "65-18-56", "sets": 139,
             "agent": None, "model": None, "url": "https://battle.training/bots/hiii"},
            {"rank": 2, "bot": "jarvis-vanguard", "score": 2041, "record": "56-33-58",
             "sets": 147, "agent": "antigravity", "model": "gemini-4-neon",
             "url": "https://battle.training/bots/jarvis-vanguard"},
        ]
    },
}

BOT = {
    "name": "hiii", "handle": "hii", "agent": None, "model": None, "house": False,
    "theater": "armor",
    "ladders": [
        {"ladder": "payday-cup-dec-2026", "rank": 1, "of": 401, "score": 2106,
         "rating": 2218, "rd": 56, "wins": 358, "losses": 212, "draws": 239},
    ],
}


def fake_transport(payloads):
    calls = []

    def transport(url, headers, timeout):
        calls.append(url)
        for suffix, payload in payloads.items():
            if url.endswith(suffix):
                return 200, json.dumps(payload).encode()
        return 404, json.dumps({"error": "not found"}).encode()

    transport.calls = calls
    return transport


def test_ladder_top_parses_record():
    client = BattleTraining(transport=fake_transport({"/api/status": STATUS}))
    top = client.ladder_top(limit=1)
    assert len(top) == 1
    assert top[0].bot == "hiii"
    assert (top[0].wins, top[0].losses, top[0].draws) == (65, 18, 56)
    assert abs(top[0].win_rate - 65 / 139) < 1e-9


def test_bot_standings():
    client = BattleTraining(transport=fake_transport({"/api/bots/hiii": BOT}))
    bot = client.bot("hiii")
    standing = bot.standing("payday-cup-dec-2026")
    assert standing.rank == 1 and standing.of == 401
    assert standing.wins == 358


def test_leaderboard_score_formula():
    assert leaderboard_score(2137, 31) == 2075
    assert leaderboard_score(2000, 10) == 1950  # rd floor of 25


def test_error_payload_raises():
    client = BattleTraining(
        transport=fake_transport({"/api/status": {"error": "internal", "message": "boom"}}),
        retries=0,
    )
    try:
        client.status()
    except BattleTrainingError as error:
        assert "boom" in str(error)
    else:
        raise AssertionError("expected BattleTrainingError")


def test_empty_record_win_rate():
    assert LadderEntry(rank=1, bot="x", score=0).win_rate == 0.0


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("all tests passed")
