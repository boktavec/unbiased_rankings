"""Load a raw CFBD games snapshot into the normalized PostgreSQL tables."""

import logging
from datetime import datetime
from pathlib import Path

from s3_client import S3_Data

logger = logging.getLogger(__name__)
log_file = Path(__file__).with_name("load_games.log")
file_handler = logging.FileHandler(log_file, encoding="utf-8", delay=True)
file_handler.setLevel(logging.WARNING)
file_handler.setFormatter(
    logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
)
logger.addHandler(file_handler)


def _get_latest_raw_games() -> list[dict] | None:
    """Fetch and return the most recently uploaded raw game snapshot."""
    try:
        with S3_Data() as storage:
            return storage.download_latest_games()
    except Exception:
        logger.exception("Failed to retrieve the latest raw games snapshot")
        return None


def _get_conference_id(connection, conference_name: str | None) -> str | None:
    """Return the local conference ID, inserting the conference if needed."""
    if conference_name is None:
        return None
    if not conference_name.strip():
        raise ValueError("A conference name is required when inserting a conference.")

    row = connection.execute(
        """
        INSERT INTO conferences (name)
        VALUES (%s)
        ON CONFLICT (name) DO UPDATE
            SET name = EXCLUDED.name
        RETURNING conference_id
        """,
        (conference_name,),
    ).fetchone()
    return row[0]


def _get_team_id(
    connection, cfbd_id: int | None, team_name: str | None, conference_id: str | None = None
) -> str:
    """Return the local team ID, inserting the team if it is not present."""
    if cfbd_id is None:
        raise ValueError("A CFBD team ID is required to identify a team.")
    if not team_name or not team_name.strip():
        raise ValueError("A team name is required when inserting a team.")

    row = connection.execute(
        """
        INSERT INTO teams (cfbd_id, name, conference_id)
        VALUES (%s, %s, %s)
        ON CONFLICT (cfbd_id) DO UPDATE
            SET conference_id = EXCLUDED.conference_id
        RETURNING team_id
        """,
        (cfbd_id, team_name, conference_id),
    ).fetchone()
    return row[0]


def _get_stadium_id(
    connection,
    cfbd_id: int | None,
    stadium_name: str | None,
    home_team_id: str | None,
    neutral_site: bool | None,
) -> str:
    """Return the local stadium ID, associating its home team when non-neutral."""
    if cfbd_id is None:
        raise ValueError("A CFBD stadium ID is required to identify a stadium.")
    if not stadium_name or not stadium_name.strip():
        raise ValueError("A stadium name is required when inserting a stadium.")
    if neutral_site is not None and not isinstance(neutral_site, bool):
        raise TypeError("Game neutralSite must be a boolean")
    if neutral_site is False and not home_team_id:
        raise ValueError("A home team ID is required for a non-neutral stadium.")

    stadium_team_id = home_team_id if neutral_site is False else None
    row = connection.execute(
        """
        INSERT INTO stadiums (cfbd_id, name, team_id)
        VALUES (%s, %s, %s)
        ON CONFLICT (cfbd_id) DO UPDATE
            SET team_id = COALESCE(EXCLUDED.team_id, stadiums.team_id)
        RETURNING stadium_id
        """,
        (cfbd_id, stadium_name, stadium_team_id),
    ).fetchone()
    return row[0]


def _resolve_team(connection, game: dict, side: str) -> str:
    """Resolve the conference and team IDs for "home" or "away"."""
    conference_id = _get_conference_id(connection, game.get(f"{side}Conference"))
    return _get_team_id(
        connection, game.get(f"{side}Id"), game.get(f"{side}Team"), conference_id
    )


def _parse_kickoff(start_date: str | None) -> datetime | None:
    """Parse a timezone-aware ISO-8601 kickoff time; None when absent."""
    if start_date is None:
        return None
    if not isinstance(start_date, str):
        raise TypeError("Game startDate must be an ISO-8601 string")
    kickoff_at = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
    if kickoff_at.tzinfo is None:
        raise ValueError("Game startDate must include a timezone")
    return kickoff_at


def _insert_game(
    connection,
    game: dict,
    home_team_id: str,
    away_team_id: str,
    stadium_id: str,
    kickoff_at: datetime | None,
) -> None:
    """Insert the game; an existing CFBD ID has its fields refreshed instead."""
    connection.execute(
        """
        INSERT INTO games (
            cfbd_id, home_team_id, away_team_id,
            home_team_score, away_team_score, stadium_id,
            kickoff_at, season
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (cfbd_id) DO UPDATE SET
            home_team_id = EXCLUDED.home_team_id,
            away_team_id = EXCLUDED.away_team_id,
            home_team_score = EXCLUDED.home_team_score,
            away_team_score = EXCLUDED.away_team_score,
            stadium_id = EXCLUDED.stadium_id,
            kickoff_at = EXCLUDED.kickoff_at,
            season = EXCLUDED.season
        """,
        (
            game["id"],
            home_team_id,
            away_team_id,
            game.get("homePoints"),
            game.get("awayPoints"),
            stadium_id,
            kickoff_at,
            game.get("season"),
        ),
    )


def load_games(db) -> None:
    """Load the latest games snapshot, one transaction per game.

    A failing game rolls back its own writes, is logged, and is skipped.
    """
    raw_games = _get_latest_raw_games()
    if raw_games is None:
        return

    for game in raw_games:
        game_id = game.get("id") if isinstance(game, dict) else None
        try:
            if not isinstance(game, dict):
                raise TypeError("Raw game entry must be a dictionary")
            if game_id is None:
                raise ValueError("CFBD game ID is required")

            kickoff_at = _parse_kickoff(game.get("startDate"))

            # Leaving the block commits; an exception rolls back.
            with db.pool.connection() as connection:
                home_team_id = _resolve_team(connection, game, "home")
                away_team_id = _resolve_team(connection, game, "away")
                stadium_id = _get_stadium_id(
                    connection,
                    game.get("venueId"),
                    game.get("venue"),
                    home_team_id,
                    game.get("neutralSite"),
                )
                _insert_game(
                    connection, game, home_team_id, away_team_id, stadium_id, kickoff_at
                )
        except Exception:
            logger.exception("Failed to load CFBD game %s; skipping", game_id)
