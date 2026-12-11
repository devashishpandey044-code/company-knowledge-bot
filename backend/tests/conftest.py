"""Shared test setup. pytest runs this file before any test."""

import os

# Tests use their own fixed settings, never your private .env values.
# Environment variables take priority over the .env file in pydantic-settings.
os.environ["JWT_SECRET"] = "test-only-secret-key-long-enough-for-hs256-signing-0123456789"
os.environ["ENVIRONMENT"] = "test"
