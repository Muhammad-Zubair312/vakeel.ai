"""Optional cloud secret manager integration.

Local/CI/dev keep using python-dotenv's .env loading (Settings' model_config
points at .env — see app/config.py) — this module is a no-op unless
SECRETS_PROVIDER is explicitly set, so it changes nothing for existing
flows.

In production, set SECRETS_PROVIDER=aws or SECRETS_PROVIDER=gcp plus the
corresponding secret id/name, and call load_secrets_into_env() once at
process startup *before* the first get_settings() call (app/main.py does
this at import time, immediately below the `import app.config` in this
module's docstring's spirit — see the call site there). Fetched keys are
injected via os.environ.setdefault, so an explicitly-set env var (e.g. a
container-level override) always wins over the secret manager's value.

Both cloud SDKs (boto3, google-cloud-secret-manager) are optional — they're
not in requirements.txt, install whichever one your deployment target needs.
"""

import json
import logging
import os

logger = logging.getLogger("vakeel.secrets_provider")


def _load_aws_secret(secret_id: str) -> dict:
    try:
        import boto3
    except ImportError as exc:
        raise RuntimeError(
            "SECRETS_PROVIDER=aws requires boto3 — pip install boto3"
        ) from exc

    client = boto3.client("secretsmanager", region_name=os.environ.get("AWS_REGION", "us-east-1"))
    response = client.get_secret_value(SecretId=secret_id)
    return json.loads(response["SecretString"])


def _load_gcp_secret(secret_name: str) -> dict:
    try:
        from google.cloud import secretmanager
    except ImportError as exc:
        raise RuntimeError(
            "SECRETS_PROVIDER=gcp requires google-cloud-secret-manager — "
            "pip install google-cloud-secret-manager"
        ) from exc

    client = secretmanager.SecretManagerServiceClient()
    response = client.access_secret_version(name=secret_name)
    return json.loads(response.payload.data.decode("utf-8"))


def load_secrets_into_env() -> None:
    """Fetch a JSON secret blob (one key per Settings field) and merge it
    into os.environ, if SECRETS_PROVIDER is configured. No-op otherwise."""
    provider = os.environ.get("SECRETS_PROVIDER", "").lower()

    if not provider or provider == "env":
        return

    if provider == "aws":
        secret_id = os.environ["AWS_SECRET_ID"]  # e.g. "vakeel-ai/production"
        secrets = _load_aws_secret(secret_id)
    elif provider == "gcp":
        secret_name = os.environ["GCP_SECRET_NAME"]  # full resource name, e.g.
        # "projects/vakeel-ai/secrets/production/versions/latest"
        secrets = _load_gcp_secret(secret_name)
    else:
        raise RuntimeError(f"Unknown SECRETS_PROVIDER: {provider!r} (expected 'aws' or 'gcp')")

    for key, value in secrets.items():
        os.environ.setdefault(key, str(value))

    logger.info("secrets_provider.loaded", extra={"provider": provider, "key_count": len(secrets)})
