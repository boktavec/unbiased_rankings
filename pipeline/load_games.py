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


def _get_conference_id(db, conference_name: str | None) -> str | None:
    """Return the local conference ID, inserting the conference if needed."""
    if conference_name is None:
        return None

    try:
        if not conference_name.strip():
            raise ValueError("A conference name is required when inserting a conference.")

        with db.pool.connection() as connection:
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
    except Exception:
        logger.exception("Failed to get conference ID for %s", conference_name)
        return None


def _get_team_id(
    db, cfbd_id: int | None, team_name: str | None, conference_id: str | None = None
) -> str | None:
    """Return the local team ID, inserting the team if it is not present."""
    try:
        if cfbd_id is None:
            raise ValueError("A CFBD team ID is required to identify a team.")
        if not team_name or not team_name.strip():
            raise ValueError("A team name is required when inserting a team.")

        with db.pool.connection() as connection:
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
    except Exception:
        logger.exception("Failed to get team ID for CFBD team %s", cfbd_id)
        return None


def _get_stadium_id(
    db,
    cfbd_id: int | None,
    stadium_name: str | None,
    home_team_id: str | None,
    neutral_site: bool | None,
) -> str | None:
    """Return the local stadium ID, associating its home team when non-neutral."""
    try:
        if cfbd_id is None:
            raise ValueError("A CFBD stadium ID is required to identify a stadium.")
        if not stadium_name or not stadium_name.strip():
            raise ValueError("A stadium name is required when inserting a stadium.")
        if neutral_site is not None and not isinstance(neutral_site, bool):
            raise TypeError("Game neutralSite must be a boolean")
        if neutral_site is False and not home_team_id:
            raise ValueError("A home team ID is required for a non-neutral stadium.")

        stadium_team_id = home_team_id if neutral_site is False else None
        with db.pool.connection() as connection:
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
    except Exception:
        logger.exception("Failed to get stadium ID for CFBD venue %s", cfbd_id)
        return None


def load_games(db) -> None:
    """Load the latest games snapshot, skipping failed games independently."""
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

            home_conference_name = game.get("homeConference")
            home_conference_id = _get_conference_id(db, home_conference_name)
            if home_conference_name is not None and home_conference_id is None:
                logger.warning("Skipping CFBD game %s: could not resolve home conference", game_id)
                continue

            home_team_id = _get_team_id(
                db, game.get("homeId"), game.get("homeTeam"), home_conference_id
            )
            if home_team_id is None:
                logger.warning("Skipping CFBD game %s: could not resolve home team", game_id)
                continue

            away_conference_name = game.get("awayConference")
            away_conference_id = _get_conference_id(db, away_conference_name)
            if away_conference_name is not None and away_conference_id is None:
                logger.warning("Skipping CFBD game %s: could not resolve away conference", game_id)
                continue

            away_team_id = _get_team_id(
                db, game.get("awayId"), game.get("awayTeam"), away_conference_id
            )
            if away_team_id is None:
                logger.warning("Skipping CFBD game %s: could not resolve away team", game_id)
                continue

            stadium_id = _get_stadium_id(
                db,
                game.get("venueId"),
                game.get("venue"),
                home_team_id,
                game.get("neutralSite"),
            )
            if stadium_id is None:
                logger.warning("Skipping CFBD game %s: could not resolve stadium", game_id)
                continue

            kickoff_at = game.get("startDate")
            if kickoff_at is not None:
                if not isinstance(kickoff_at, str):
                    raise TypeError("Game startDate must be an ISO-8601 string")
                kickoff_at = datetime.fromisoformat(kickoff_at.replace("Z", "+00:00"))
                if kickoff_at.tzinfo is None:
                    raise ValueError("Game startDate must include a timezone")

            with db.pool.connection() as connection:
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
                        game_id,
                        home_team_id,
                        away_team_id,
                        game.get("homePoints"),
                        game.get("awayPoints"),
                        stadium_id,
                        kickoff_at,
                        game.get("season"),
                    ),
                )
        except Exception:
            logger.exception("Failed to load CFBD game %s; skipping", game_id)
