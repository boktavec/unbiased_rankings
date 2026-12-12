import os
import unittest
from unittest.mock import Mock, patch

import cfbd

from cfbd_client import CFBD_Data


class CFBDDataTests(unittest.TestCase):
    def test_get_games_uses_configured_client_and_filters(self):
        expected_games = [Mock()]
        api_client = Mock()
        games_api = Mock()
        games_api.get_games.return_value = expected_games

        with (
            patch.dict(os.environ, {"CFBD_API_KEY": "test-key"}),
            patch("cfbd_client.cfbd.Configuration") as configuration,
            patch("cfbd_client.cfbd.ApiClient", return_value=api_client) as api_client_factory,
            patch("cfbd_client.cfbd.GamesApi", return_value=games_api) as games_api_factory,
        ):
            with CFBD_Data() as client:
                result = client.get_games(
                    year=2025,
                    classification=cfbd.DivisionClassification("fbs"),
                    season_type=cfbd.SeasonType("regular"),
                )

            configuration.assert_called_once_with(access_token="test-key")
            api_client_factory.assert_called_once_with(configuration.return_value)
            games_api_factory.assert_called_once_with(api_client)
            games_api.get_games.assert_called_once_with(
                year=2025,
                classification=cfbd.DivisionClassification("fbs"),
                season_type=cfbd.SeasonType("regular"),
            )
            api_client.close.assert_called_once_with()
            self.assertIs(result, expected_games)


if __name__ == "__main__":
    unittest.main()
