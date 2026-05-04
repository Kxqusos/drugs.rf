from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def compose_service_block(compose: str, service: str) -> str:
    start = compose.index(f"  {service}:\n")
    next_service = re.search(r"\n  [A-Za-z0-9_-]+:\n", compose[start + 1 :])
    if next_service is None:
        return compose[start:]
    return compose[start : start + 1 + next_service.start()]


class InfraConfigTest(unittest.TestCase):
    def test_gitlab_ci_defines_required_stages_and_jobs(self) -> None:
        ci = read(".gitlab-ci.yml")

        for stage in ("lint", "test", "build", "compose-config", "security-scan", "e2e"):
            self.assertIn(f"- {stage}", ci)

        for command in (
            "npx --yes @redocly/cli lint packages/api-contracts/openapi.yaml",
            "npm test",
            "npm run typecheck",
            "npm run build",
            "docker compose --env-file .env.example config",
            "trivy fs",
        ):
            self.assertIn(command, ci)

    def test_nginx_routes_web_and_api_gateway_with_request_ids(self) -> None:
        nginx = read("infra/nginx/default.conf.template")

        self.assertIn("proxy_pass ${WEB_SERVICE_URL}", nginx)
        self.assertIn("proxy_pass ${API_GATEWAY_SERVICE_URL}", nginx)
        self.assertIn("location /api/v1/", nginx)
        self.assertIn("proxy_set_header X-Request-ID", nginx)
        self.assertIn("proxy_set_header X-Forwarded-For", nginx)

    def test_prometheus_scrapes_all_service_metrics_with_env_targets(self) -> None:
        prometheus = read("infra/prometheus/prometheus.yml")

        for target in (
            "${API_GATEWAY_METRICS_TARGET}",
            "${AUTH_METRICS_TARGET}",
            "${SEARCH_METRICS_TARGET}",
            "${CART_METRICS_TARGET}",
            "${AI_ASSISTANT_METRICS_TARGET}",
            "${ANALYTICS_METRICS_TARGET}",
            "${SUBSCRIPTIONS_METRICS_TARGET}",
        ):
            self.assertIn(target, prometheus)

    def test_loki_alloy_and_grafana_provisioning_exist(self) -> None:
        loki = read("infra/loki/loki.yml")
        alloy = read("infra/alloy/config.alloy")
        dashboard = read("infra/grafana/dashboards/drugs-rf-overview.json")
        datasource = read("infra/grafana/provisioning/datasources/datasources.yml")
        dashboards = read("infra/grafana/provisioning/dashboards/dashboards.yml")

        self.assertIn("schema_config", loki)
        self.assertIn("loki.write", alloy)
        self.assertIn('env("LOKI_SERVICE_URL")', alloy)
        self.assertIn("API latency", dashboard)
        self.assertIn("Error rate", dashboard)
        self.assertIn("External source health", dashboard)
        self.assertIn("Search volume", dashboard)
        self.assertIn("Prometheus", datasource)
        self.assertIn("Loki", datasource)
        self.assertIn("drugs-rf", dashboards)

    def test_compose_mounts_observability_and_nginx_configs(self) -> None:
        compose = read("docker-compose.yml")

        for mount in (
            "./infra/nginx/default.conf.template",
            "./infra/prometheus/prometheus.yml",
            "./infra/loki/loki.yml",
            "./infra/alloy/config.alloy",
            "./infra/grafana/provisioning",
            "./infra/grafana/dashboards",
        ):
            self.assertIn(mount, compose)

    def test_compose_builds_first_party_images_locally(self) -> None:
        compose = read("docker-compose.yml")

        for service in (
            "web",
            "api-gateway",
            "auth",
            "search",
            "cart",
            "ai-assistant",
            "analytics",
            "subscriptions",
        ):
            block = compose_service_block(compose, service)
            self.assertIn("    build:\n", block)

        for dockerfile in ("apps/web/Dockerfile", "services/Dockerfile"):
            self.assertTrue((ROOT / dockerfile).is_file(), f"{dockerfile} must exist")


if __name__ == "__main__":
    unittest.main()
