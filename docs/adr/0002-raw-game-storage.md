# ADR 0002: Store raw game snapshots in S3-compatible object storage

- **Status:** Accepted
- **Decision:** Store each fetched FBS season response as a timestamped JSON object in the local SeaweedFS S3 bucket.

## Context

The pipeline needs to retain the raw CFBD response so rankings can be reproduced from the original season data. Raw snapshots should remain separate from later cleaned and modeled data. S3-compatible storage will also be used in production, so local development should use the same storage interface.

## Options considered

- **Local filesystem:** Simple for development, but does not match the production storage interface.
- **S3-compatible object storage:** Works for production and supports a local-compatible implementation. SeaweedFS was selected for local development because MinIO is no longer maintained and the project already has SeaweedFS experience.

## Decision and consequences

Use S3-compatible object storage in production and SeaweedFS locally through its S3 API and boto3. Connection details and credentials are provided through environment variables; real credentials stay out of Git. The pipeline serializes the season's games as JSON and uploads them under a UTC date/time key with microsecond precision (`games_YYYYMMDDTHHMMSS.ffffffZ.json`). The timestamp keeps snapshots chronologically ordered and distinct across runs; the pipeline checks for an existing key and skips rather than overwriting it. Uploads are retried up to three times. After the final failure, the error is logged and the pipeline continues instead of stopping, so an S3 failure does not block downstream pipeline work. This choice reflects prior experience with a single failure shutting down an entire pipeline.

This keeps the raw-data interface consistent between local development and production, while snapshots remain straightforward to inspect or replay. Local ingestion requires SeaweedFS to be running and its S3 settings to be configured. Best-effort upload means a snapshot may be missing even though later pipeline work continues; the logged error is the signal to investigate or recover it. The existence check and upload are separate operations, so the initial pipeline assumes a single writer; concurrent writers could race on an identical key.
