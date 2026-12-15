"""Python client and CLI for the public battle.training API."""

from .client import (
    BattleTraining,
    BattleTrainingError,
    Bot,
    BotStanding,
    LadderEntry,
    leaderboard_score,
)

__all__ = [
    "BattleTraining",
    "BattleTrainingError",
    "Bot",
    "BotStanding",
    "LadderEntry",
    "leaderboard_score",
]

__version__ = "0.1.0"
