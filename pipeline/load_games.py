"""Load a raw CFBD games snapshot into the normalized PostgreSQL tables."""

import logging

from s3_client import S3_Data

logger = logging.getLogger(__name__)


def _get_latest_raw_games() -> list[dict] | None:
    """Fetch and return the most recently uploaded raw game snapshot."""
    try:
        with S3_Data() as storage:
            return storage.download_latest_games()
    except Exception:
        logger.exception("Failed to retrieve the latest raw games snapshot")
        return None

def _get_team_id(db, cfbd_id: int, team_name: str) -> str | None:
    """Return the local team ID, inserting the team if it is not present."""
    try:
        if cfbd_id is None:
            raise ValueError("A CFBD team ID is required to identify a team.")
        if not team_name or not team_name.strip():
            raise ValueError("A team name is required when inserting a team.")

        with db.pool.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO teams (cfbd_id, name)
                VALUES (%s, %s)
                ON CONFLICT (cfbd_id) DO UPDATE
                    SET cfbd_id = EXCLUDED.cfbd_id
                RETURNING team_id
                """,
                (cfbd_id, team_name),
            ).fetchone()
            return row[0]
    except Exception:
        logger.exception("Failed to get team ID for CFBD team %s", cfbd_id)
        return None


def _get_stadium_id(db, cfbd_id: int, stadium_name: str) -> str | None:
    """Return the local stadium ID, inserting the stadium if it is not present."""
    try:
        if cfbd_id is None:
            raise ValueError("A CFBD stadium ID is required to identify a stadium.")
        if not stadium_name or not stadium_name.strip():
            raise ValueError("A stadium name is required when inserting a stadium.")

        with db.pool.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO stadiums (cfbd_id, name)
                VALUES (%s, %s)
                ON CONFLICT (cfbd_id) DO UPDATE
                    SET cfbd_id = EXCLUDED.cfbd_id
                RETURNING stadium_id
                """,
                (cfbd_id, stadium_name),
            ).fetchone()
            return row[0]
    except Exception:
        logger.exception("Failed to get stadium ID for CFBD venue %s", cfbd_id)
        return None


def load_games(raw_games, db):
    """Resolve reference IDs and persist the games in a raw snapshot."""
    raise NotImplementedError("Game loading is not implemented yet.")
