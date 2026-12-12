import cfbd
from dotenv import load_dotenv

from cfbd_client import CFBD_Data
from s3_client import S3_Data

load_dotenv()

with CFBD_Data() as client:
    games = client.get_games(
        year=2025,
        classification=cfbd.DivisionClassification("fbs"),
        season_type=cfbd.SeasonType("regular"),
    )

if games is not None:
    with S3_Data() as client:
        client.upload_games(games)
