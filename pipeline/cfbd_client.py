import logging
import os

import cfbd

logger = logging.getLogger(__name__)


class CFBD_Data:
    def __init__(self):
        configuration = cfbd.Configuration(
            access_token=os.environ["CFBD_API_KEY"],
        )
        self.api_client = cfbd.ApiClient(configuration)
        self.games_api = cfbd.GamesApi(self.api_client)

    def get_games(
        self,
        year: int,
        classification: cfbd.DivisionClassification,
        season_type: cfbd.SeasonType,
    ):
        for attempt in range(3):
            try:
                return self.games_api.get_games(
                    year=year,
                    classification=classification,
                    season_type=season_type,
                )
            except Exception:
                if attempt == 2:
                    logger.exception("CFBD get_games failed after 3 attempts")
                    return None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.api_client.close()
