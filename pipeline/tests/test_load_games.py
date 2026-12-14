import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, Mock, patch

from load_games import (
    _get_conference_id,
    _get_latest_raw_games,
    _get_stadium_id,
    _get_team_id,
    load_games,
)


class LoadGamesHelperTests(unittest.TestCase):
    @staticmethod
    def _game(game_id, home_id=101, neutral_site=False):
        return {
            "id": game_id,
            "season": 2025,
            "startDate": "2025-08-30T19:30:00Z",
            "venueId": 303,
            "venue": "Example Stadium",
            "neutralSite": neutral_site,
            "homeConference": "Big 12",
            "awayConference": "Big 12",
            "homeId": home_id,
            "homeTeam": "Home University",
            "homePoints": 28,
            "awayId": 202,
            "awayTeam": "Away University",
            "awayPoints": 17,
        }

    @staticmethod
    def _db(inserted_games, fail_game_ids=()):
        db = MagicMock()
        connection = db.pool.connection.return_value.__enter__.return_value

        def execute(query, params):
            if "INSERT INTO conferences" in query:
                return Mock(fetchone=Mock(return_value=("000007",)))
            if "INSERT INTO teams" in query:
                return Mock(fetchone=Mock(return_value=(f"{params[0]:06d}",)))
            if "INSERT INTO stadiums" in query:
                return Mock(fetchone=Mock(return_value=(f"{params[0]:06d}",)))
            if "INSERT INTO games" in query:
                if params[0] in fail_game_ids:
                    raise RuntimeError("game insert failed")
                inserted_games.append(params)
                return Mock()
            raise AssertionError(f"Unexpected SQL: {query}")

        connection.execute.side_effect = execute
        return db, connection

    def test_load_games_maps_raw_fields_and_upserts_game(self):
        inserted_games = []
        db, connection = self._db(inserted_games)

        with patch("load_games.S3_Data") as storage_factory:
            storage_factory.return_value.__enter__.return_value.download_latest_games.return_value = [
                self._game(9001)
            ]
            load_games(db)

        self.assertEqual(
            inserted_games,
            [(9001, "000101", "000202", 28, 17, "000303", datetime(2025, 8, 30, 19, 30, tzinfo=timezone.utc), 2025)],
        )
        game_insert = connection.execute.call_args_list[-1].args[0]
        self.assertIn("ON CONFLICT (cfbd_id) DO UPDATE", game_insert)
        stadium_insert = next(
            call for call in connection.execute.call_args_list
            if "INSERT INTO stadiums" in call.args[0]
        )
        self.assertEqual(stadium_insert.args[1], (303, "Example Stadium", "000101"))
        team_inserts = [
            call.args[1]
            for call in connection.execute.call_args_list
            if "INSERT INTO teams" in call.args[0]
        ]
        self.assertEqual(
            team_inserts,
            [(101, "Home University", "000007"), (202, "Away University", "000007")],
        )

    def test_neutral_site_stadium_is_not_assigned_to_home_team(self):
        inserted_games = []
        db, connection = self._db(inserted_games)

        with patch("load_games.S3_Data") as storage_factory:
            storage_factory.return_value.__enter__.return_value.download_latest_games.return_value = [
                self._game(9010, neutral_site=True)
            ]
            load_games(db)

        stadium_insert = next(
            call for call in connection.execute.call_args_list
            if "INSERT INTO stadiums" in call.args[0]
        )
        self.assertEqual(stadium_insert.args[1], (303, "Example Stadium", None))

    def test_load_games_aborts_when_raw_snapshot_cannot_be_read(self):
        db = MagicMock()
        with patch("load_games.S3_Data") as storage_factory:
            storage_factory.return_value.__enter__.return_value.download_latest_games.side_effect = RuntimeError(
                "bucket unavailable"
            )
            with self.assertLogs("load_games", level="ERROR"):
                load_games(db)
        db.pool.connection.assert_not_called()

    def test_load_games_skips_bad_game_and_continues(self):
        inserted_games = []
        db, _ = self._db(inserted_games, fail_game_ids={9001})

        with patch("load_games.S3_Data") as storage_factory:
            storage_factory.return_value.__enter__.return_value.download_latest_games.return_value = [
                self._game(9001), self._game(9002)
            ]
            with self.assertLogs("load_games", level="ERROR") as logs:
                load_games(db)

        self.assertEqual([row[0] for row in inserted_games], [9002])
        self.assertTrue(any("game insert failed" in message for message in logs.output))

    def test_load_games_skips_unresolved_reference_and_continues(self):
        inserted_games = []
        db, _ = self._db(inserted_games)

        with patch("load_games.S3_Data") as storage_factory:
            storage_factory.return_value.__enter__.return_value.download_latest_games.return_value = [
                self._game(9001, home_id=None), self._game(9002)
            ]
            with self.assertLogs("load_games", level="WARNING"):
                load_games(db)

        self.assertEqual([row[0] for row in inserted_games], [9002])

    def test_get_latest_raw_games_returns_list_of_dictionaries(self):
        expected_games = [{"id": 123, "homeTeam": "A"}, {"id": 456, "homeTeam": "B"}]
        with patch("load_games.S3_Data") as storage_factory:
            storage = storage_factory.return_value.__enter__.return_value
            storage.download_latest_games.return_value = expected_games

            result = _get_latest_raw_games()

        self.assertEqual(result, expected_games)
        self.assertTrue(all(isinstance(game, dict) for game in result))

    def test_logs_snapshot_retrieval_error_and_returns_none(self):
        with patch("load_games.S3_Data") as storage_factory:
            storage = storage_factory.return_value.__enter__.return_value
            storage.download_latest_games.side_effect = RuntimeError("bucket unavailable")

            with self.assertLogs("load_games", level="ERROR") as logs:
                result = _get_latest_raw_games()

        self.assertIsNone(result)
        self.assertIn("bucket unavailable", logs.output[0])

    def test_upserts_conference_by_name_and_returns_local_id(self):
        db = MagicMock()
        connection = db.pool.connection.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.return_value = ("000007",)

        conference_id = _get_conference_id(db, "Big 12")

        self.assertEqual(conference_id, "000007")
        query, params = connection.execute.call_args.args
        self.assertIn("ON CONFLICT (name)", query)
        self.assertIn("RETURNING conference_id", query)
        self.assertEqual(params, ("Big 12",))

    def test_missing_conference_name_returns_none_without_query(self):
        db = Mock()

        self.assertIsNone(_get_conference_id(db, None))
        db.pool.connection.assert_not_called()

    def test_logs_conference_query_error_and_returns_none(self):
        db = MagicMock()
        connection = db.pool.connection.return_value.__enter__.return_value
        connection.execute.side_effect = RuntimeError("conference query failed")

        with self.assertLogs("load_games", level="ERROR") as logs:
            result = _get_conference_id(db, "Big 12")

        self.assertIsNone(result)
        self.assertIn("conference query failed", logs.output[0])

    def test_upserts_by_cfbd_id_and_returns_local_team_id(self):
        db = MagicMock()
        connection = db.pool.connection.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.return_value = ("000123",)

        team_id = _get_team_id(db, 123, "Example University")

        self.assertEqual(team_id, "000123")
        query, params = connection.execute.call_args.args
        self.assertIn("ON CONFLICT (cfbd_id)", query)
        self.assertIn("conference_id = EXCLUDED.conference_id", query)
        self.assertIn("RETURNING team_id", query)
        self.assertEqual(params, (123, "Example University", None))

    def test_upserts_stadium_by_cfbd_id_and_returns_local_id(self):
        db = MagicMock()
        connection = db.pool.connection.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.return_value = ("000042",)

        stadium_id = _get_stadium_id(db, 987, "Example Stadium", "home01", False)

        self.assertEqual(stadium_id, "000042")
        query, params = connection.execute.call_args.args
        self.assertIn("ON CONFLICT (cfbd_id)", query)
        self.assertIn("RETURNING stadium_id", query)
        self.assertIn("COALESCE(EXCLUDED.team_id, stadiums.team_id)", query)
        self.assertEqual(params, (987, "Example Stadium", "home01"))

    def test_stadium_lookup_error_is_logged_and_returns_none(self):
        db = Mock()

        with self.assertLogs("load_games", level="ERROR"):
            stadium_id = _get_stadium_id(db, None, "Example Stadium", None, True)

        self.assertIsNone(stadium_id)
        db.pool.connection.assert_not_called()

    def test_requires_cfbd_id(self):
        db = Mock()

        with self.assertLogs("load_games", level="ERROR"):
            result = _get_team_id(db, None, "Example University")

        self.assertIsNone(result)
        db.pool.connection.assert_not_called()

    def test_requires_team_name(self):
        db = Mock()

        with self.assertLogs("load_games", level="ERROR"):
            result = _get_team_id(db, 123, "  ")

        self.assertIsNone(result)
        db.pool.connection.assert_not_called()

    def test_logs_database_error_and_returns_none(self):
        db = MagicMock()
        connection = db.pool.connection.return_value.__enter__.return_value
        connection.execute.side_effect = RuntimeError("database unavailable")

        with self.assertLogs("load_games", level="ERROR") as logs:
            result = _get_team_id(db, 123, "Example University")

        self.assertIsNone(result)
        self.assertIn("database unavailable", logs.output[0])


if __name__ == "__main__":
    unittest.main()
