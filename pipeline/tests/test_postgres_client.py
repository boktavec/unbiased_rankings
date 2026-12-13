import os
import unittest
from unittest.mock import patch

from postgres_client import Postgres_Data


class PostgresDataTests(unittest.TestCase):
    def test_creates_pool_on_instance_and_closes_it_on_context_exit(self):
        with (
            patch.dict(os.environ, {"DATABASE_URL": "postgresql://user:pass@localhost/db"}),
            patch("postgres_client.ConnectionPool") as pool_factory,
        ):
            pool = pool_factory.return_value

            with Postgres_Data() as client:
                self.assertIs(client.pool, pool)

            pool_factory.assert_called_once_with(
                conninfo="postgresql://user:pass@localhost/db",
                min_size=1,
                max_size=5,
            )
            pool.close.assert_called_once_with()

    def test_close_closes_pool(self):
        with (
            patch.dict(os.environ, {"DATABASE_URL": "postgresql://user:pass@localhost/db"}),
            patch("postgres_client.ConnectionPool") as pool_factory,
        ):
            client = Postgres_Data()
            client.close()

            pool_factory.return_value.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
