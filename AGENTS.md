# Repository Guidelines

## Project Context

`drugs.rf` is a planned monorepo for a Russian pharmacy search service. Core flow: registration, geolocation, medicine search, nearest 10 pharmacies, cart selection, and one-click route building. The AI assistant may suggest non-prescription or low-risk medicine names and trigger search from chat, but must not diagnose users.

Use `docs/initial.md` as the product brief. The visual reference is the provided pharmacy-search mockup: light/dark themes, search-first layout, pharmacy cards, map panel, quick categories, and visible AI assistant.

## Project Structure & Module Organization

Current files: `README.md`, `docs/initial.md`, `.gitignore`. No source code, tests, Docker files, or CI config exist.

Target structure:

- `apps/web/`: Next.js 16.2.4 TypeScript frontend.
- `services/<name>/`: FastAPI microservices on Python 3.14.4.
- `packages/`: shared TypeScript or API contracts.
- `infra/`: Docker, Nginx, GitLab CI, observability, deployment.
- `docs/` for product, architecture, API, and design notes.

## Stack & Integrations

Backend: FastAPI, SQLAlchemy, PostgreSQL 17, Redis, Argon2, Nginx, and Kafka only when needed. Frontend: Next.js 16.2.4 with TypeScript. Metrics: Grafana, Prometheus, Loki, Alloy.

Integrations: OpenRouter via the Python OpenAI-compatible client, Yandex Maps API, and `http://ref003.ru/index.php/search`.

## Build, Test, and Development Commands

No runnable build or test commands exist. Do not document fake commands. When tooling is added, record exact commands: `docker compose up`, `npm test`, or `pytest`.

Useful checks:

- `git status --short`: inspect local changes.
- `rg --files`: list repository files.
- `git log --oneline -8`: review commit history.

## Coding Style & Design Rules

Follow the light/dark palettes in `docs/initial.md`. Preserve the reference direction: readable UI, search focus, pharmacy cards, map context, quick category pills, and clear AI assistant affordance.

Add debug logging around external APIs, search aggregation, geolocation, routing, and AI responses. Anonymous search logs may power "most frequent queries"; do not attach them to user identity.

## Testing Guidelines

Add tests with the first implementation code. Cover search aggregation, auth, API clients, AI safety constraints, pharmacy selection, cart, routing, themes, and AI search handoff.

## GitLab, Commits & Pull Requests

DevOps is GitLab. The agent is authorized to GitLab through MCP here; use GitLab MCP for issues, MRs, pipeline checks, and comments.

Commit history only has `first commit`. Use short imperative commits, for example `Add initial API service`. Pull requests need scope, verification, linked issues, and screenshots for UI changes.

## Agent-Specific Instructions

Keep changes scoped and do not invent tooling. If adding a dependency, config, or service, add files and documentation.
