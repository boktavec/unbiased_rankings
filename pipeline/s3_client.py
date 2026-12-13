import json
import logging
import os
from datetime import date, datetime, timezone
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def _json_default(value: Any):
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


class S3_Data:
    def __init__(self):
        self.bucket = os.environ["S3_BUCKET"]
        self.client = boto3.client(
            "s3",
            endpoint_url=os.environ["S3_ENDPOINT_URL"],
            aws_access_key_id=os.environ["S3_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["S3_SECRET_ACCESS_KEY"],
            region_name=os.environ["S3_REGION"],
            use_ssl=os.environ.get("S3_USE_SSL", "true").lower() == "true",
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )

    def _object_exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
        except ClientError as error:
            code = error.response.get("Error", {}).get("Code")
            if code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
        return True

    def download_latest_games(self) -> list[dict[str, Any]]:
        latest_object = None
        paginator = self.client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket, Prefix="games_"):
            for obj in page.get("Contents", []):
                if not obj["Key"].endswith(".json"):
                    continue
                if latest_object is None or obj["LastModified"] > latest_object["LastModified"]:
                    latest_object = obj

        if latest_object is None:
            raise FileNotFoundError(f"No raw games snapshots found in s3://{self.bucket}")

        key = latest_object["Key"]
        response = self.client.get_object(Bucket=self.bucket, Key=key)
        games = json.loads(response["Body"].read())
        if not isinstance(games, list) or not all(isinstance(game, dict) for game in games):
            raise ValueError(f"Raw games object {key} must contain a JSON array of objects.")

        logger.info("Downloaded latest games snapshot from s3://%s/%s", self.bucket, key)
        return games

    def upload_games(self, games: list[Any]) -> str | None:
        filename = datetime.now(timezone.utc).strftime("games_%Y%m%dT%H%M%S.%fZ.json")
        if self._object_exists(filename):
            logger.info("Skipping existing S3 object %s", filename)
            return None

        body = json.dumps(games, default=_json_default, ensure_ascii=False).encode("utf-8")
        for attempt in range(3):
            try:
                self.client.put_object(
                    Bucket=self.bucket,
                    Key=filename,
                    Body=body,
                    ContentType="application/json",
                )
                break
            except Exception:
                if attempt == 2:
                    logger.exception("S3 games upload failed after 3 attempts")
                    return None

        logger.info("Uploaded games to s3://%s/%s", self.bucket, filename)
        return filename

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.client.close()
