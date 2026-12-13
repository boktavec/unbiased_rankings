import unittest
from unittest.mock import MagicMock, Mock, patch

from load_games import _get_latest_raw_games, _get_stadium_id, _get_team_id


class LoadGamesHelperTests(unittest.TestCase):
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

    def test_upserts_by_cfbd_id_and_returns_local_team_id(self):
        db = MagicMock()
        connection = db.pool.connection.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.return_value = ("000123",)

        team_id = _get_team_id(db, 123, "Example University")

        self.assertEqual(team_id, "000123")
        query, params = connection.execute.call_args.args
        self.assertIn("ON CONFLICT (cfbd_id)", query)
        self.assertIn("RETURNING team_id", query)
        self.assertEqual(params, (123, "Example University"))

    def test_upserts_stadium_by_cfbd_id_and_returns_local_id(self):
        db = MagicMock()
        connection = db.pool.connection.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.return_value = ("000042",)

        stadium_id = _get_stadium_id(db, 987, "Example Stadium")

        self.assertEqual(stadium_id, "000042")
        query, params = connection.execute.call_args.args
        self.assertIn("ON CONFLICT (cfbd_id)", query)
        self.assertIn("RETURNING stadium_id", query)
        self.assertEqual(params, (987, "Example Stadium"))

    def test_stadium_lookup_error_is_logged_and_returns_none(self):
        db = Mock()

        with self.assertLogs("load_games", level="ERROR"):
            stadium_id = _get_stadium_id(db, None, "Example Stadium")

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
