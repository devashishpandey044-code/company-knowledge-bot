"""Shared test setup. pytest runs this file before any test."""

import os

# Tests use their own fixed settings, never your private .env values.
# Environment variables take priority over the .env file in pydantic-settings.
os.environ["JWT_SECRET"] = "test-only-secret-key-long-enough-for-hs256-signing-0123456789"
os.environ["ENVIRONMENT"] = "test"
# The test suite signs up many users per minute from one "IP"; the IP limit gets its own test
os.environ["AUTH_REQUESTS_PER_IP_PER_MINUTE"] = "100000"
# LiteLLM normally downloads a model price list when imported; tests use the built-in copy
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
