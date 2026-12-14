import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, Mock, patch

from load_games import (
    _get_conference_id,
    _get_latest_raw_games,
    _get_stadium_id,
    _get_team_id,
    _parse_kickoff,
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

    def test_load_games_uses_one_transaction_per_game(self):
        inserted_games = []
        db, _ = self._db(inserted_games)

        with patch("load_games.S3_Data") as storage_factory:
            storage_factory.return_value.__enter__.return_value.download_latest_games.return_value = [
                self._game(9001), self._game(9002)
            ]
            load_games(db)

        self.assertEqual(db.pool.connection.call_count, 2)

    def test_load_games_skips_unresolved_reference_and_continues(self):
        inserted_games = []
        db, _ = self._db(inserted_games)

        with patch("load_games.S3_Data") as storage_factory:
            storage_factory.return_value.__enter__.return_value.download_latest_games.return_value = [
                self._game(9001, home_id=None), self._game(9002)
            ]
            with self.assertLogs("load_games", level="ERROR"):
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

    def test_parse_kickoff_handles_zulu_and_offset_times(self):
        expected = datetime(2025, 8, 30, 19, 30, tzinfo=timezone.utc)

        self.assertEqual(_parse_kickoff("2025-08-30T19:30:00Z"), expected)
        self.assertEqual(_parse_kickoff("2025-08-30T14:30:00-05:00"), expected)

    def test_parse_kickoff_allows_missing_start_date(self):
        self.assertIsNone(_parse_kickoff(None))

    def test_parse_kickoff_rejects_naive_time(self):
        with self.assertRaisesRegex(ValueError, "timezone"):
            _parse_kickoff("2025-08-30T19:30:00")

    def test_parse_kickoff_rejects_non_string(self):
        with self.assertRaises(TypeError):
            _parse_kickoff(1756582200)

    def test_parse_kickoff_rejects_invalid_string(self):
        with self.assertRaises(ValueError):
            _parse_kickoff("not a date")

    def test_upserts_conference_by_name_and_returns_local_id(self):
        connection = MagicMock()
        connection.execute.return_value.fetchone.return_value = ("000007",)

        conference_id = _get_conference_id(connection, "Big 12")

        self.assertEqual(conference_id, "000007")
        query, params = connection.execute.call_args.args
        self.assertIn("ON CONFLICT (name)", query)
        self.assertIn("RETURNING conference_id", query)
        self.assertEqual(params, ("Big 12",))

    def test_missing_conference_name_returns_none_without_query(self):
        connection = Mock()

        self.assertIsNone(_get_conference_id(connection, None))
        connection.execute.assert_not_called()

    def test_conference_query_error_is_raised(self):
        connection = MagicMock()
        connection.execute.side_effect = RuntimeError("conference query failed")

        with self.assertRaisesRegex(RuntimeError, "conference query failed"):
            _get_conference_id(connection, "Big 12")

    def test_upserts_by_cfbd_id_and_returns_local_team_id(self):
        connection = MagicMock()
        connection.execute.return_value.fetchone.return_value = ("000123",)

        team_id = _get_team_id(connection, 123, "Example University")

        self.assertEqual(team_id, "000123")
        query, params = connection.execute.call_args.args
        self.assertIn("ON CONFLICT (cfbd_id)", query)
        self.assertIn("conference_id = EXCLUDED.conference_id", query)
        self.assertIn("RETURNING team_id", query)
        self.assertEqual(params, (123, "Example University", None))

    def test_upserts_stadium_by_cfbd_id_and_returns_local_id(self):
        connection = MagicMock()
        connection.execute.return_value.fetchone.return_value = ("000042",)

        stadium_id = _get_stadium_id(connection, 987, "Example Stadium", "home01", False)

        self.assertEqual(stadium_id, "000042")
        query, params = connection.execute.call_args.args
        self.assertIn("ON CONFLICT (cfbd_id)", query)
        self.assertIn("RETURNING stadium_id", query)
        self.assertIn("COALESCE(EXCLUDED.team_id, stadiums.team_id)", query)
        self.assertEqual(params, (987, "Example Stadium", "home01"))

    def test_stadium_requires_cfbd_id(self):
        connection = Mock()

        with self.assertRaises(ValueError):
            _get_stadium_id(connection, None, "Example Stadium", None, True)
        connection.execute.assert_not_called()

    def test_team_requires_cfbd_id(self):
        connection = Mock()

        with self.assertRaises(ValueError):
            _get_team_id(connection, None, "Example University")
        connection.execute.assert_not_called()

    def test_team_requires_team_name(self):
        connection = Mock()

        with self.assertRaises(ValueError):
            _get_team_id(connection, 123, "  ")
        connection.execute.assert_not_called()

    def test_team_database_error_is_raised(self):
        connection = MagicMock()
        connection.execute.side_effect = RuntimeError("database unavailable")

        with self.assertRaisesRegex(RuntimeError, "database unavailable"):
            _get_team_id(connection, 123, "Example University")


if __name__ == "__main__":
    unittest.main()
