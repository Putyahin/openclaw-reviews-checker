# OpenClaw Reviews Checker — Project State

## Overview
Docker-based deployment of OpenClaw (coollabsio/openclaw) — an AI agent platform with Telegram bot integration and web UI.

## Project Structure
```
D:/Projects/OpenClawTest/
├── Dockerfile                        # Custom image: removes browser nginx block, adds curl/jq/git
├── docker-compose.yml                # Service definition (builds from Dockerfile + Firecrawl stack)
├── .env                              # API keys and secrets (not committed)
├── PROJECT_STATE.md                  # This file
├── firecrawl-src/                    # Firecrawl source (cloned from GitHub, built locally)
│   └── apps/
│       ├── api/                      # Firecrawl API + all workers (single container)
│       ├── playwright-service-ts/    # Playwright browser service
│       └── nuq-postgres/             # Custom PostgreSQL with pg_cron + nuq.sql
└── workspace/
    ├── USER.md                       # Agent's info about the user (bind-mounted)
    ├── SOUL.md                       # Agent personality/behaviour (bind-mounted)
    └── skills/
        └── herb/
            ├── SKILL.md              # /herb slash command definition
            └── herb.py               # TripAdvisor scraper (Python, requests + difflib)
```

## Docker Setup

### Image
- Built from `./Dockerfile` (not pulled directly)
- Tag: `openclaw-custom:latest`
- Base: `coollabsio/openclaw:latest`
- Adds: `curl`, `jq`, `git`
- Patches: removes `/browser/` nginx upstream block (fixes crash when browser sidecar is absent)
- Does NOT drop to `node` user — base image runs as root

### docker-compose.yml
- Container: `openclaw`
- Port: `18789:18789`
- Volume: `openclaw-data:/data` (persistent agent state)
- Restart: `unless-stopped`
- Bind mounts:
  - `./workspace/USER.md` → `/data/workspace/USER.md`
  - `./workspace/SOUL.md` → `/data/workspace/SOUL.md`
  - `./workspace/skills` → `/data/workspace/skills`

### Environment Variables (.env)
| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Gemini API key (fallback LLM, free tier) |
| `FIRECRAWL_API_KEY` | Web scraping bypass for Cloudflare-protected sites |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token |
| `TELEGRAM_ALLOW_FROM` | Allowed Telegram user ID (allowlist mode — private bot) |
| `AUTH_USERNAME` / `AUTH_PASSWORD` | Web UI basic auth |
| `OPENCLAW_GATEWAY_TOKEN` | Gateway bearer token |
| `OPENCLAW_PRIMARY_MODEL` | `ollama/qwen3.5:27b` (active) |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` |
| `ANTHROPIC_API_KEY` | Commented out (available if needed) |
| `OPENAI_API_KEY` | Commented out (available if needed) |

### Config (docker-compose.yml hardcoded)
- `OPENCLAW_GATEWAY_BIND=lan` — gateway accessible on LAN
- `DISABLE_BROWSER=true` — browser tool hidden from agent
- `TELEGRAM_ALLOW_FROM=${TELEGRAM_ALLOW_FROM}` — private bot, Vitalii only

## LLM Provider
- **Active:** Local Ollama (`qwen3.5:27b`)
- **Fallback available:** Gemini Flash (`google/gemini-2.0-flash`, key in .env), Anthropic (commented out)
- **Model env var:** `OPENCLAW_PRIMARY_MODEL` (not `PRIMARY_MODEL`)
- **Note:** Models smaller than ~27B hallucinate instead of calling tools. qwen3.5:9b appeared to work on first run but subsequent runs skipped `exec` entirely — invented fake review data and did web searches instead of running the script. Use `qwen3.5:27b` or another 26B+ model.

## Custom Skills

### /herb
- **File:** `workspace/skills/herb/herb.py`
- **Command:** `/herb` in Telegram
- **What it does:** Scrapes Herbert Park Hotel TripAdvisor reviews (paginates via TripAdvisor's `orN` offset URL pattern — 10 reviews per page, offset increments by 10; stops when all reviews on a page are older than the 1st of the month), extracts staff names from guest reviews for the current month, and returns the top 10 names with mention counts
- **Name extraction:** Regex patterns cover passive voice, active voice, gratitude/shoutouts, role+name, "service from X", "see X", multi-name lists, and multi-word names such as `John Micael` / `Maria Soledad`; the filter also blocks common capitalized non-name words like `Everything`, `Management`, and `Cocktails`
- **Management replies:** Review responses are parsed separately; they are not counted as standalone mentions, but can be used to confirm or clarify a guest-mentioned name when the reply says things like "X whom you kindly mentioned"
- **Name normalisation:** `difflib.SequenceMatcher` fuzzy deduplication (threshold 0.72, length tolerance ±3) merges variant spellings — e.g. `Giuliania` → `Giuliana`, and uppercase initials can be attributed to a matching full name when only one candidate exists
- **Output hardening:** The skill prompt instructs OpenClaw to relay stdout exactly, and the script wraps the payload in `BEGIN_HERB_OUTPUT` / `END_HERB_OUTPUT` markers to reduce LLM paraphrasing
- **Scraping:** Uses Firecrawl if `FIRECRAWL_API_KEY` + `FIRECRAWL_BASE_URL` are set, otherwise falls back to direct HTTP with browser headers

## Known Issues & Fixes Applied
| Issue | Fix |
|---|---|
| nginx crash: `host not found in upstream "browser"` | Patched entrypoint.sh in Dockerfile to remove the `/browser/` location block |
| `TELEGRAM_DM_POLICY=open` conflicts with `TELEGRAM_ALLOW_FROM=<id>` | Removed `TELEGRAM_DM_POLICY` from docker-compose; defaults to allowlist mode |
| Stale `dmPolicy=open` persisted in volume | Always use `docker compose down -v` when changing auth/channel config |
| `PRIMARY_MODEL` env var ignored | Correct var is `OPENCLAW_PRIMARY_MODEL` |
| `BROWSER_ENABLED=false` caused nginx crash | Removed from docker-compose; use `DISABLE_BROWSER=true` only |
| `USER node` in Dockerfile broke entrypoint | Removed — base image runs as root |
| Firecrawl config object stripped by doctor | Not needed — `FIRECRAWL_API_KEY` and `FIRECRAWL_BASE_URL` env vars are read directly by OpenClaw |
| `firecrawl-api` crash-looping (NUQ: Docker not found) | New Firecrawl requires PostgreSQL + RabbitMQ; added `nuq-postgres` and `rabbitmq` services, use `--start-docker` command with `NUQ_DATABASE_URL` env var |
| `firecrawl-api` old FLY_PROCESS_GROUP worker pattern | Removed `firecrawl-worker` — new Firecrawl bundles everything in a single `api` container |
| openclaw crashing: `Unrecognized key: "firecrawl"` | Removed `patch-entrypoint.py` injection — gateway also validates config and rejects unknown keys; `FIRECRAWL_BASE_URL` env var is sufficient |
| Local LLM hallucinates (skips tool calls) | Sub-27B models skip `exec` and generate fake answers; qwen3.5:9b failed after first run — use `qwen3.5:27b` or another 26B+ model |
| `gemma4:26b` reformatted `/herb` output | Model followed the tool call but paraphrased the returned text, dropped counts/names, and even produced the wrong month (`April 2024` instead of `April 2026`); reverted to `qwen3.5:27b` and hardened the skill/script output |
| `OPENCLAW_PRIMARY_MODEL` env var ignored after first run | OpenClaw persists model to `/data/.openclaw/openclaw.json`; use `docker compose up -d` (not `docker restart`) to apply `.env` changes |

## Useful Commands
```bash
# Start all containers
docker compose up -d

# Rebuild only openclaw after Dockerfile changes
docker compose build openclaw && docker compose up -d openclaw

# Rebuild everything (slow — rebuilds Firecrawl from source)
docker compose build --no-cache && docker compose up -d

# Restart with fresh volume (clears agent state/config)
docker compose down -v && docker compose up -d

# Restart without clearing state
docker compose down && docker compose up -d

# Logs
docker logs openclaw --tail 50
docker logs firecrawl-api --tail 30

# Check container env
docker exec openclaw sh -c "env | grep -E 'GEMINI|FIRECRAWL|TELEGRAM|MODEL'"

# Test Firecrawl is working (from host, requires port mapping — or use exec)
docker exec openclaw curl -s http://firecrawl-api:3002/v1/scrape \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com"}' | head -c 200
```

## Firecrawl Self-Hosted Stack
5 containers (all within the same Docker Compose project):
| Container | Image | Role |
|---|---|---|
| `firecrawl-api` | built from `firecrawl-src/apps/api` | API + workers (RabbitMQ consumers, nuq workers) |
| `firecrawl-playwright` | built from `firecrawl-src/apps/playwright-service-ts` | Playwright browser for JS-heavy pages |
| `firecrawl-postgres` | built from `firecrawl-src/apps/nuq-postgres` | PostgreSQL with pg_cron + nuq schema |
| `firecrawl-rabbitmq` | `rabbitmq:3-management` | Message queue for job distribution |
| `firecrawl-redis` | `redis:alpine` | Rate limiting + session store |

Key env vars passed to `firecrawl-api`:
- `NUQ_DATABASE_URL=postgresql://postgres:postgres@nuq-postgres:5432/postgres`
- `NUQ_RABBITMQ_URL=amqp://rabbitmq:5672`
- `command: ["node", "dist/src/harness.js", "--start-docker"]` — skips Docker-in-Docker postgres setup when `NUQ_DATABASE_URL` is set

OpenClaw connects via:
- `FIRECRAWL_BASE_URL=http://firecrawl-api:3002` (env var, read natively by OpenClaw)
- `FIRECRAWL_API_KEY=fc-...` (env var, also read natively)
- No config injection needed — OpenClaw reads both env vars directly

## Current Status
- [x] Container running (`openclaw-custom:latest`, healthy)
- [x] Telegram bot working (private, allowlist mode)
- [x] LLM: Ollama `qwen3.5:27b` (local)
- [x] Firecrawl self-hosted running (5 containers)
- [x] `/herb` skill deployed
- [x] USER.md / SOUL.md persisted outside container
