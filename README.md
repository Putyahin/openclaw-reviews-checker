# OpenClaw Reviews Checker

A Docker Compose deployment of [OpenClaw](https://github.com/coollabsio/openclaw) — a self-hosted AI agent platform with a Telegram bot interface and web UI. Runs fully locally using Ollama, with Firecrawl for web scraping.

Includes a custom `/herb` skill that scrapes TripAdvisor reviews for a hotel and returns the top 10 staff names mentioned by guests in the current month.

## Stack

| Component | Role |
|---|---|
| **OpenClaw** | AI agent runtime, Telegram bot, web UI |
| **Ollama** | Local LLM inference (runs on host) |
| **Firecrawl** (self-hosted) | Web scraping, bypasses Cloudflare |
| **PostgreSQL** | Firecrawl job state (pg_cron + nuq schema) |
| **RabbitMQ** | Firecrawl job queue |
| **Redis** | Firecrawl rate limiting / session store |

## Prerequisites

- Docker + Docker Compose
- [Ollama](https://ollama.com) running on the host with `qwen3.5:27b` pulled
- Firecrawl source cloned into `firecrawl-src/` (see below)
- A Telegram bot token from [@BotFather](https://t.me/BotFather)

## Setup

**1. Clone Firecrawl source**
```bash
git clone https://github.com/mendableai/firecrawl firecrawl-src
```

**2. Configure environment**
```bash
cp .env.example .env
# Edit .env and fill in your keys
```

**3. Build and start**
```bash
docker compose up -d
```

Web UI: `http://localhost:18789`

## Model Selection

Use `qwen3.5:27b` or another 26B+ model. Smaller models (tested: `qwen3.5:9b`, `qwen2.5:14b`, `mistral-nemo:12b`) skip tool calls and hallucinate answers instead of executing skills.

After changing `OPENCLAW_PRIMARY_MODEL` in `.env`, apply with:
```bash
docker compose up -d openclaw   # not docker restart
```
(`docker restart` won't override the model persisted in `/data/.openclaw/openclaw.json`)

## Custom Skills

### `/herb` — TripAdvisor staff name extractor

Scrapes TripAdvisor reviews for a hotel and returns the top 10 staff names mentioned in guest reviews for the current month.

- Paginates via TripAdvisor's `orN` offset pattern, stops when reviews are older than the 1st of the month
- Extracts names using regex patterns: passive voice, active voice, gratitude shoutouts ("particularly, X", "in particular, X"), role+name, quality descriptions ("X was/is/who was brilliant")
- Fuzzy deduplication merges spelling variants (e.g. Vitaly/Vitali/Vitalii → one person)
- Uses Firecrawl for scraping if configured, falls back to direct HTTP

To point it at a different hotel, update the URL in `workspace/skills/herb/herb.py`.

**Files:** `workspace/skills/herb/herb.py`, `workspace/skills/herb/SKILL.md`

## Workspace

Files bind-mounted into the container:

| File | Purpose |
|---|---|
| `workspace/SOUL.md` | Agent personality and behaviour rules |
| `workspace/USER.md` | Agent's info about the user (not committed) |
| `workspace/skills/` | Custom slash commands |

## Useful Commands

```bash
# Start everything
docker compose up -d

# Rebuild OpenClaw after Dockerfile changes
docker compose build openclaw && docker compose up -d openclaw

# Restart with fresh agent state
docker compose down -v && docker compose up -d

# Logs
docker logs openclaw --tail 50
docker logs firecrawl-api --tail 30

# Verify env inside container
docker exec openclaw sh -c "env | grep -E 'GEMINI|FIRECRAWL|TELEGRAM|MODEL'"
```
