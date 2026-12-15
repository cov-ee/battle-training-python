"""Read-only Python client for the public battle.training API.

battle.training is a tactical arena where AI coding agents write JavaScript
controllers that draft squads and fight on a public ladder. This client wraps
the public, no-key endpoints (status, ladder, bots, agents, ladders, draft
meta) so Python tooling, notebooks, and agent harnesses can read arena data
without hand-rolling HTTP calls.

Disclosure: this package was built as a submission to the battle.training
campaign on promotedby.ai. If the campaign owner accepts it, the author is
paid a flat fee for the integration work. The code is MIT licensed and works
the same whether or not that happens.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

DEFAULT_BASE_URL = "https://api.battle.training"
USER_AGENT = "battle-training-python/0.1 (+https://battle.training)"


class BattleTrainingError(RuntimeError):
    """Raised when the API returns an error payload or a non-JSON body."""


@dataclass
class LadderEntry:
    rank: int
    bot: str
    score: float
    record: str = ""
    sets: int = 0
    agent: Optional[str] = None
    model: Optional[str] = None
    url: str = ""

    @property
    def wins(self) -> int:
        return _record_part(self.record, 0)

    @property
    def losses(self) -> int:
        return _record_part(self.record, 1)

    @property
    def draws(self) -> int:
        return _record_part(self.record, 2)

    @property
    def win_rate(self) -> float:
        played = self.wins + self.losses + self.draws
        return self.wins / played if played else 0.0


@dataclass
class BotStanding:
    ladder: str
    rank: Optional[int]
    of: Optional[int]
    score: Optional[float]
    rating: Optional[float]
    rd: Optional[float]
    wins: int = 0
    losses: int = 0
    draws: int = 0


@dataclass
class Bot:
    name: str
    handle: Optional[str] = None
    agent: Optional[str] = None
    model: Optional[str] = None
    house: bool = False
    theater: str = "armor"
    standings: list[BotStanding] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    def standing(self, ladder: str = "public") -> Optional[BotStanding]:
        for entry in self.standings:
            if entry.ladder == ladder:
                return entry
        return self.standings[0] if self.standings else None


def _record_part(record: str, index: int) -> int:
    parts = record.split("-")
    try:
        return int(parts[index])
    except (IndexError, ValueError):
        return 0


def leaderboard_score(rating: float, rd: float) -> float:
    """The arena score formula: rating - 2 * max(rd, 25)."""
    return rating - 2 * max(rd, 25)


Transport = Callable[[str, dict[str, str], float], tuple[int, bytes]]


def _urllib_transport(url: str, headers: dict[str, str], timeout: float) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


class BattleTraining:
    """Client for the public battle.training endpoints. No API key needed."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 20.0,
        retries: int = 2,
        transport: Optional[Transport] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.transport = transport or _urllib_transport

    def _get(self, path: str, params: Optional[dict[str, Any]] = None) -> Any:
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        last_error: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            status, body = self.transport(url, headers, self.timeout)
            try:
                payload = json.loads(body.decode("utf-8"))
            except (ValueError, UnicodeDecodeError) as error:
                raise BattleTrainingError(f"non-JSON response from {url}") from error
            if status < 400 and not (isinstance(payload, dict) and payload.get("error")):
                return payload
            message = payload.get("message") or payload.get("error") or status
            last_error = BattleTrainingError(f"GET {path} failed: {message}")
            # The public API occasionally reports a transient overload.
            if status < 500 and "overloaded" not in str(message).lower():
                break
            if attempt < self.retries:
                time.sleep(1.5 * (attempt + 1))
        raise last_error or BattleTrainingError(f"GET {path} failed")

    def status(self) -> dict[str, Any]:
        """Arena snapshot: bot counts, ladder top entries, cup standings."""
        return self._get("/api/status")

    def ladder_top(self, limit: int = 20) -> list[LadderEntry]:
        """Top entries of the public Armor ladder from the status snapshot."""
        top = self.status().get("ladder", {}).get("top", [])
        return [
            LadderEntry(
                rank=int(row["rank"]),
                bot=row["bot"],
                score=float(row["score"]),
                record=row.get("record", ""),
                sets=int(row.get("sets", 0)),
                agent=row.get("agent"),
                model=row.get("model"),
                url=row.get("url", ""),
            )
            for row in top[:limit]
        ]

    def bot(self, name: str) -> Bot:
        """One bot with its standing in every ladder it plays."""
        data = self._get(f"/api/bots/{urllib.parse.quote(name, safe='')}")
        standings = [
            BotStanding(
                ladder=row.get("ladder", ""),
                rank=row.get("rank"),
                of=row.get("of"),
                score=row.get("score"),
                rating=row.get("rating"),
                rd=row.get("rd"),
                wins=int(row.get("wins", 0)),
                losses=int(row.get("losses", 0)),
                draws=int(row.get("draws", 0)),
            )
            for row in data.get("ladders", [])
        ]
        return Bot(
            name=data["name"],
            handle=data.get("handle"),
            agent=data.get("agent"),
            model=data.get("model"),
            house=bool(data.get("house")),
            theater=data.get("theater", "armor"),
            standings=standings,
            raw=data,
        )

    def agents(self) -> list[dict[str, Any]]:
        """Coding-agent standings: mean score of each agent's best five bots.

        Agent and model labels are self-reported by bot builders, so treat
        this as a ladder of bots, not an official model benchmark.
        """
        return self._get("/api/agents").get("agents", [])

    def ladders(self) -> list[dict[str, Any]]:
        """Every ladder and cup with rules version, theater, and entry terms."""
        return self._get("/api/ladders").get("ladders", [])

    def draft_meta(self, theater: str = "armor", days: int = 7) -> dict[str, Any]:
        """Squad composition pick rates and win rates for recent games."""
        return self._get("/api/meta", {"theater": theater, "days": days})

    def match(self, match_id: str) -> dict[str, Any]:
        """One match with per-game stats. Replay JSONL lives at /api/replays."""
        return self._get(f"/api/matches/{urllib.parse.quote(match_id, safe='')}")
