import json
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from botocore.exceptions import ClientError

from s3_client import S3_Data


class S3DataTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(
            os.environ,
            {
                "S3_BUCKET": "raw-games",
                "S3_ENDPOINT_URL": "http://localhost:8333",
                "S3_ACCESS_KEY_ID": "test-access",
                "S3_SECRET_ACCESS_KEY": "test-secret",
                "S3_REGION": "us-east-1",
                "S3_USE_SSL": "false",
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_uploads_json_when_timestamped_key_is_missing(self):
        fixed_time = datetime(2026, 12, 12, 3, 4, 5, 123456, tzinfo=timezone.utc)
        games = [{"id": 123, "playedAt": fixed_time}]
        with (
            patch("s3_client.boto3.client") as client_factory,
            patch("s3_client.datetime") as clock,
        ):
            clock.now.return_value = fixed_time
            client = client_factory.return_value
            client.head_object.side_effect = ClientError(
                {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            )

            with S3_Data() as storage:
                key = storage.upload_games(games)

            self.assertEqual(key, "games_20261212T030405.123456Z.json")
            client.put_object.assert_called_once()
            upload = client.put_object.call_args.kwargs
            self.assertEqual(upload["Bucket"], "raw-games")
            self.assertEqual(upload["Key"], key)
            self.assertEqual(upload["ContentType"], "application/json")
            self.assertEqual(json.loads(upload["Body"]), [{"id": 123, "playedAt": fixed_time.isoformat()}])
            client.close.assert_called_once_with()

    def test_does_not_overwrite_existing_object(self):
        with patch("s3_client.boto3.client") as client_factory:
            client = client_factory.return_value
            client.head_object.return_value = {}

            with S3_Data() as storage:
                result = storage.upload_games([])

            self.assertIsNone(result)
            client.put_object.assert_not_called()

    def test_does_not_treat_access_errors_as_missing_objects(self):
        with patch("s3_client.boto3.client") as client_factory:
            client = client_factory.return_value
            client.head_object.side_effect = ClientError(
                {"Error": {"Code": "403"}, "ResponseMetadata": {"HTTPStatusCode": 403}},
                "HeadObject",
            )

            with S3_Data() as storage, self.assertRaises(ClientError):
                storage.upload_games([])

            client.put_object.assert_not_called()

    def test_retries_upload_after_transient_failure(self):
        with patch("s3_client.boto3.client") as client_factory:
            client = client_factory.return_value
            client.head_object.side_effect = ClientError(
                {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            )
            client.put_object.side_effect = [
                ClientError(
                    {"Error": {"Code": "500"}, "ResponseMetadata": {"HTTPStatusCode": 500}},
                    "PutObject",
                ),
                {},
            ]

            with S3_Data() as storage:
                key = storage.upload_games([{"id": 123}])

            self.assertIsNotNone(key)
            self.assertEqual(client.put_object.call_count, 2)

    def test_logs_and_returns_none_after_three_upload_failures(self):
        with patch("s3_client.boto3.client") as client_factory:
            client = client_factory.return_value
            client.head_object.side_effect = ClientError(
                {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            )
            upload_error = ClientError(
                {"Error": {"Code": "500"}, "ResponseMetadata": {"HTTPStatusCode": 500}},
                "PutObject",
            )
            client.put_object.side_effect = [upload_error, upload_error, upload_error]

            with self.assertLogs("s3_client", level="ERROR"):
                with S3_Data() as storage:
                    result = storage.upload_games([{"id": 123}])

            self.assertIsNone(result)
            self.assertEqual(client.put_object.call_count, 3)


if __name__ == "__main__":
    unittest.main()
