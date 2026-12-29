"""Export each service's OpenAPI spec and build the gateway spec from them.

Usage (from the repository root):  python3 scripts/export_openapi.py   (or: make openapi)

Steps:
1. Ask each backend service (ingestion, analytics, ai) and the gateway for its OpenAPI spec by
   running a short Python snippet inside that service's own uv environment. Services are
   separate projects, so this script never imports their code directly.
2. Write services/<name>/openapi.json for ingestion, analytics and ai.
3. Build services/gateway/openapi.json by copying each forwarded operation and every schema
   from the service specs (contracts/gateway.md). The gateway never redefines schemas, so the
   services stay the single source of truth and the generated UI types cannot drift.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "services"

# Gateway path -> (backend service, backend path). Mirrors contracts/gateway.md.
ROUTE_MAP: dict[str, tuple[str, str]] = {
    "/api/uploads/{file_type}": ("ingestion", "/uploads/{file_type}"),
    "/api/metrics/summary": ("analytics", "/metrics/summary"),
    "/api/metrics/spend": ("analytics", "/metrics/spend"),
    "/api/metrics/agents": ("analytics", "/metrics/agents"),
    "/api/metrics/paths": ("analytics", "/metrics/paths"),
    "/api/metrics/scoring": ("analytics", "/metrics/scoring"),
    "/api/ai/status": ("ai", "/ai/status"),
    "/api/ai/judge-runs": ("ai", "/ai/judge-runs"),
    "/api/calls/{call_id}/history": ("analytics", "/calls/{call_id}/history"),
    "/api/query/options": ("analytics", "/query/options"),
    "/api/query": ("analytics", "/query"),
    "/api/ai/questions": ("ai", "/ai/questions"),
    "/api/ai/spend": ("ai", "/ai/spend"),
    "/api/ai/spend/report.md": ("ai", "/ai/spend/report.md"),
    "/api/ai/takeaways": ("ai", "/ai/takeaways"),
    "/api/ai/call-summaries": ("ai", "/ai/call-summaries"),
}


def fetch_spec(service: str) -> dict[str, Any]:
    """Return a service's OpenAPI spec by running its app inside its own environment.

    Args:
        service: Service folder name under services/ (and its Python package name).

    Returns:
        The OpenAPI document as a dictionary.

    Raises:
        RuntimeError: If the service's app cannot be loaded.
    """
    snippet = (
        "import json; "
        f"from {service}.main import create_app; "
        "print(json.dumps(create_app().openapi()))"
    )
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, INGESTION_DB_PATH=str(Path(tmp) / "export.db"))
        result = subprocess.run(
            ["uv", "run", "--quiet", "python", "-c", snippet],
            cwd=SERVICES / service,
            env=env,
            capture_output=True,
            text=True,
        )
    if result.returncode != 0:
        raise RuntimeError(f"Could not export the {service} spec:\n{result.stderr}")
    return json.loads(result.stdout.strip().splitlines()[-1])


def merge_schemas(target: dict[str, Any], source: dict[str, Any], service: str) -> None:
    """Copy component schemas from a service spec into the gateway spec.

    Args:
        target: The gateway's components.schemas mapping (updated in place).
        source: The service spec.
        service: Service name, used in error messages.

    Raises:
        ValueError: If two services define the same schema name differently.
    """
    for name, schema in source.get("components", {}).get("schemas", {}).items():
        if name in target and target[name] != schema:
            raise ValueError(f"Schema '{name}' from {service} conflicts with another service.")
        target[name] = schema


def build_gateway_spec(
    gateway: dict[str, Any], backends: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Build the gateway spec from its own routes plus the forwarded service operations.

    Args:
        gateway: The gateway app's own OpenAPI spec (health route).
        backends: Service specs keyed by service name.

    Returns:
        The merged gateway OpenAPI document.
    """
    spec = {key: value for key, value in gateway.items() if key not in ("paths", "components")}
    spec["paths"] = {p: op for p, op in gateway.get("paths", {}).items() if p not in ROUTE_MAP}
    schemas: dict[str, Any] = {}
    merge_schemas(schemas, gateway, "gateway")
    for gateway_path, (service, service_path) in ROUTE_MAP.items():
        operation = backends[service].get("paths", {}).get(service_path)
        if operation is not None:
            spec["paths"][gateway_path] = operation
    for service, backend_spec in backends.items():
        merge_schemas(schemas, backend_spec, service)
    spec["components"] = {"schemas": dict(sorted(schemas.items()))}
    return spec


def write_json(path: Path, data: dict[str, Any]) -> None:
    """Write a JSON document with stable formatting.

    Args:
        path: Destination file.
        data: Document to write.
    """
    path.write_text(json.dumps(data, indent=2, sort_keys=False) + "\n")
    print(f"wrote {path.relative_to(ROOT)}")


def main() -> int:
    """Export all specs.

    Returns:
        Process exit code (0 on success).
    """
    backends = {name: fetch_spec(name) for name in ("ingestion", "analytics", "ai")}
    for name, spec in backends.items():
        write_json(SERVICES / name / "openapi.json", spec)
    gateway_spec = build_gateway_spec(fetch_spec("gateway"), backends)
    write_json(SERVICES / "gateway" / "openapi.json", gateway_spec)
    return 0


if __name__ == "__main__":
    sys.exit(main())
