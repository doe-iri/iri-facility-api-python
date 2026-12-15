"""Configuration for the IRI Facility API reference implementation."""
import json
import os

from .apilogger import get_stream_logger

LOG_LEVEL = os.environ.get("LOG_LEVEL", "DEBUG")

logger = get_stream_logger(__name__, LOG_LEVEL)

API_VERSION = "2.0.0"
API_VERSION_SHORT = "v2"

API_URL_ROOT = os.environ.get("API_URL_ROOT", "https://api.iri.nersc.gov")
API_PREFIX = os.environ.get("API_PREFIX", "/")
API_URL = os.environ.get("API_URL", f"api/{API_VERSION_SHORT}")

# lines in the description can't have indentation (markup format)
description = """
A simple implementation of the IRI facility API using python and the fastApi library.

For more information, see: [https://iri.science/](https://iri.science/)

<img src="https://iri.science/images/doe-icon-old.png" height=50 />
"""

# version is the openapi.json spec version
# /api/v2 mount point means it's the latest backward-compatible url
API_CONFIG = {
    "title": "IRI Facility API reference implementation",
    "description": description,
    "version": API_VERSION,
    "docs_url": f"/{API_URL}",
    "openapi_url": f"/{API_URL}/openapi.json",
    "contact": {"name": "Facility API contact", "url": "https://www.somefacility.gov/about/contact-us/"},
    "terms_of_service": "https://www.somefacility.gov/terms-of-service",
}
try:
    # optionally overload the init params
    d2 = json.loads(os.environ.get("IRI_API_PARAMS", "{}"))
    API_CONFIG.update(d2)
except Exception as exc:
    logger.error(f"Error parsing IRI_API_PARAMS: {exc}")


def _parse_openapi_tags(value, source):
    """Validate OpenAPI tag metadata loaded from configuration."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{source} must contain valid JSON") from exc

    if value is not None and (not isinstance(value, list) or any(not isinstance(tag, dict) for tag in value)):
        raise ValueError(f"{source} must contain a JSON array of objects or null")
    return value


# Keep supporting openapi_tags in the generic FastAPI parameters while giving
# the dedicated environment variable precedence. Pop the generic value so the
# FastAPI constructor never receives the keyword twice.
_OPENAPI_TAGS_FROM_API_PARAMS = API_CONFIG.pop("openapi_tags", None)
if "OPENAPI_TAGS" in os.environ:
    OPENAPI_TAGS = _parse_openapi_tags(os.environ["OPENAPI_TAGS"], "OPENAPI_TAGS")
else:
    OPENAPI_TAGS = _parse_openapi_tags(_OPENAPI_TAGS_FROM_API_PARAMS, "IRI_API_PARAMS.openapi_tags")

OPENTELEMETRY_ENABLED = os.environ.get("OPENTELEMETRY_ENABLED", "false").lower() == "true"
OPENTELEMETRY_DEBUG = os.environ.get("OPENTELEMETRY_DEBUG", "false").lower() == "true"
OTEL_SERVICE_NAME = os.environ.get("OTEL_SERVICE_NAME", "iri-facility-api")
OTLP_ENDPOINT = os.environ.get("OTLP_ENDPOINT", "")
OTLP_AUTHORIZATION = os.environ.get("OTLP_AUTHORIZATION", "")
OTLP_HEADERS = {"authorization": OTLP_AUTHORIZATION} if OTLP_AUTHORIZATION else {}
OTLP_INSECURE_RAW = os.environ.get("OTLP_INSECURE")
if OTLP_INSECURE_RAW is None and OPENTELEMETRY_ENABLED:
    raise ValueError("OTLP_INSECURE variable is required when OPENTELEMETRY_ENABLED is 'true'")
OTLP_INSECURE = OTLP_INSECURE_RAW is not None and OTLP_INSECURE_RAW.lower() == "true"
OTEL_SAMPLE_RATE = float(os.environ.get("OTEL_SAMPLE_RATE", "0.2"))
OTEL_TRACES_ENABLED = os.environ.get("OTEL_TRACES_ENABLED", "true").lower() == "true"
OTEL_METRICS_ENABLED = os.environ.get("OTEL_METRICS_ENABLED", "true").lower() == "true"
OTEL_METRIC_EXPORT_INTERVAL = int(os.environ.get("OTEL_METRIC_EXPORT_INTERVAL", "60000"))

# Idempotency store
# IRI_IDEMPOTENCY_STORE: fully-qualified class to use as the backing store.
#   Example: IRI_IDEMPOTENCY_STORE=demo_adapter.compute.idempotency.RedisIdempotencyStore
#   If unset, idempotency is disabled (an Idempotency-Key request returns 400).
IRI_IDEMPOTENCY_STORE = os.environ.get("IRI_IDEMPOTENCY_STORE", "")
IDEMPOTENCY_TTL_SECONDS = int(os.environ.get("IDEMPOTENCY_TTL_SECONDS", "86400"))
LOCK_TTL_SECONDS = int(os.environ.get("LOCK_TTL_SECONDS", "60"))

# Print all startup config for debugging
logger.info("IRI Facility API starting with config:")
logger.info("="*40)
logger.info(f"API_VERSION={API_VERSION}")
logger.info(f"API_CONFIG={API_CONFIG}")
logger.info(f"OPENAPI_TAGS={OPENAPI_TAGS}")
logger.info(f"API_URL_ROOT={API_URL_ROOT}")
logger.info(f"API_PREFIX={API_PREFIX}")
logger.info(f"API_URL={API_URL}")
logger.info(f"LOG_LEVEL={LOG_LEVEL}")
logger.info(f"OPENTELEMETRY_ENABLED={OPENTELEMETRY_ENABLED}")
logger.info(f"OPENTELEMETRY_DEBUG={OPENTELEMETRY_DEBUG}")
logger.info(f"OTLP_ENDPOINT={OTLP_ENDPOINT}")
logger.info(f"OTLP_INSECURE={OTLP_INSECURE}")
logger.info(f"OTEL_SERVICE_NAME={OTEL_SERVICE_NAME}")
logger.info(f"OTEL_SAMPLE_RATE={OTEL_SAMPLE_RATE}")
logger.info(f"OTEL_TRACES_ENABLED={OTEL_TRACES_ENABLED}")
logger.info(f"OTEL_METRICS_ENABLED={OTEL_METRICS_ENABLED}")
logger.info(f"OTEL_METRIC_EXPORT_INTERVAL={OTEL_METRIC_EXPORT_INTERVAL}")
logger.info(f"IRI_IDEMPOTENCY_STORE={IRI_IDEMPOTENCY_STORE if IRI_IDEMPOTENCY_STORE else '(unset, idempotency disabled)'}")
logger.info(f"IDEMPOTENCY_TTL_SECONDS={IDEMPOTENCY_TTL_SECONDS}")
logger.info(f"LOCK_TTL_SECONDS={LOCK_TTL_SECONDS}")
logger.info("="*40)
