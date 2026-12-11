# ADR-001: Use RustFS instead of MinIO for local S3-compatible storage

**Status:** Accepted · **Date:** 2026-12-11

## Context
The app stores original uploaded files in S3-compatible object storage.
The original plan used MinIO, but MinIO stopped publishing community Docker
images in October 2025 and archived the community edition.

## Decision
Use RustFS (`rustfs/rustfs`) in docker-compose for local development.

## Reasons
- S3-compatible: application code uses the standard S3 API (boto3), so it is not tied to RustFS
- Actively maintained, with an official Docker image
- Simple setup through environment variables

## Consequences
- Production can switch to AWS S3 (or another S3-compatible store) by changing only `S3_ENDPOINT_URL` and credentials
- RustFS was still in release-candidate stage when chosen; re-evaluate before production use
