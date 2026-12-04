<div align="center">

# 💰 AgentCost

### Know which agent is burning your LLM budget — per agent, per task, per user.

**A self-hosted gateway + dashboard for LLM cost attribution.**

[![Live Demo](https://img.shields.io/badge/%E2%96%B6%20LIVE%20DEMO-agentcost--sb3q.onrender.com-00D2FF?style=for-the-badge&logo=render&logoColor=black)](https://agentcost-sb3q.onrender.com/dashboard)
[![CI](https://github.com/khushiyadav-Dev/AgentCost/actions/workflows/ci.yml/badge.svg)](https://github.com/khushiyadav-Dev/AgentCost/actions/workflows/ci.yml)
![Status](https://img.shields.io/badge/status-live%20%C2%B7%20in%20progress-f0a500?style=for-the-badge)
![Phase](https://img.shields.io/badge/phase-6%20of%207%20·%20terraform-00D2FF?style=for-the-badge)
![Tests](https://img.shields.io/badge/tests-21%20passing-34d399?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

<img src="architecture.png" alt="AgentCost architecture" width="100%" />

</div>

---

## 📍 Project status

**Where it stands:** Phases 1-5 are done. Gateway, cost engine, dashboard, per-user drilldown, API keys, rate limiting and CSV export all work; 21 tests pass; the app is **live on Render**. The AWS stack exists as a Terraform module but has not been applied — there is no AWS account yet, and the module is documented with its real cost (~$20-25/month).

| Phase | What | Status |
|:--|:--|:--|
| **1 · Local MVP** | FastAPI gateway · cost engine · SQLite logging · dashboard · budget alert · offline mock provider | ✅ **done** |
| **2 · Containerise + test** | `Dockerfile` · `docker-compose.yml` · healthcheck · env config · 12 pytest tests | ✅ **done** |
| **3 · Live deploy** | Render (Docker build) · public URL · auto-seed demo data · 1m 34s first build | ✅ **done** |
| **4 · Harden** | API keys (`X-API-Key`) · rate limiting · per-user drilldown · CSV export · `/healthz` · 21 tests | ✅ **done** |
| **5 · Ship like a team** | GitHub Actions CI (tests + docker build + smoke test) · `render.yaml` blueprint | ✅ **done** |
| **6 · Real cloud** | Terraform module: ECR + ECS Fargate + ALB + CloudWatch — **`terraform validate` passes** (Terraform 1.17.2, AWS provider 5.100.0), not applied (no AWS account) | 🟡 **code ready** |
| **7 · Data layer** | RDS Postgres, HTTPS, autoscaling | ⬜ not started |

Progress detail lives in [ROADMAP.md](ROADMAP.md). Last updated: **1 Dec 2026**.

---

## 🌐 Live demo

**https://agentcost-sb3q.onrender.com/dashboard**

Deployed on Render's free tier: the instance sleeps after 15 minutes of inactivity, so
the **first load can take 30-50 seconds**. After that it responds normally. The database is
auto-seeded with 14 days of demo traffic on first boot (`AGENTCOST_AUTOSEED=0` disables it).

```bash
curl -X POST https://agentcost-sb3q.onrender.com/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Summarise this ticket","agent":"support-bot","user_id":"u_101","task":"ticket-triage"}'
```

---

## 🧩 What problem does this solve?

Teams building with LLM APIs get one number at the end of the month: a total bill. Nobody can say *which agent, feature or customer* spent it. Infrastructure FinOps tools price servers and storage — almost none attribute **token spend** back to a product surface, and per-agent cost attribution is still one of the least-solved problems in AI operations.

AgentCost is a **gateway** that sits in front of your model calls. Every request passes through it, gets tagged, priced and stored — so the dashboard can answer:

- Which **agent** is expensive? (`research-agent` vs `support-bot`)
- Which **task** is expensive? (`ticket-triage` vs `doc-summary`)
- Which **model** is doing the damage? (one `gpt-4o` call costs ~16× a `gpt-4o-mini` call)
- Are we over today's **budget**?

---

## 🖥️ What works today

<img src="dashboard.png" alt="AgentCost dashboard" width="100%" />

| | |
|---|---|
| **Gateway** | `POST /v1/chat` — tags every call with `agent`, `user_id`, `task`, `model` |
| **Cost engine** | `pricing.py` price table (USD per 1M tokens) → cost per call, per row |
| **Storage** | SQLite `calls` table: timestamp, agent, user, task, model, tokens, cost, latency |
| **Dashboard** | total spend · today vs budget · spend by agent / task / model · daily sparkline · recent calls |
| **JSON API** | `GET /api/stats` — the same data for any future frontend |
| **Budget alert** | `AGENTCOST_BUDGET` (default $5/day) → red card + `over_budget: true` in the response |
| **Playground** | `/playground` — type a prompt, pick agent/task/model, press Send; the call is priced and logged, and the dashboard moves |
| **Per-user view** | `/users` lists every user's spend; `/users/{id}` shows their agents, tasks and recent calls |
| **API keys** | create and revoke keys at `/keys`; send them as `X-API-Key` (enforced when `AGENTCOST_REQUIRE_KEY=1`) |
| **Rate limiting** | `AGENTCOST_RATE_LIMIT` calls per minute per key (default 60), returns 429 |
| **CSV export** | `/export/calls.csv` (every row) and `/export/summary.csv` (spend per agent) |
| **Health check** | `/healthz` for Render, Docker and Kubernetes probes |
| **Offline mode** | no API key needed — a mock provider answers, so the full pipeline is testable for free |
| **Real models** | set `GEMINI_API_KEY` or `OPENAI_API_KEY` and the same route calls the real model |

---

## 🚀 Run it locally

```bash
pip install -r requirements.txt

python seed.py            # optional: 14 days of demo traffic (~600 calls)
uvicorn app:app --reload  # or: python -m uvicorn app:app --reload
```

Open **http://127.0.0.1:8000/dashboard**

### With Docker (one command)

```bash
cp .env.example .env      # optional: set AGENTCOST_BUDGET / API keys
docker compose up --build
```

Same dashboard at **http://127.0.0.1:8000/dashboard**. SQLite is kept in the
`agentcost-data` volume, so data survives restarts.

### Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Send a call through the gateway:

```bash
curl -X POST http://127.0.0.1:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Summarise this ticket","agent":"support-bot","user_id":"u_101","task":"ticket-triage"}'
```

---

## ⚙️ CI and infrastructure as code

Every push runs **`.github/workflows/ci.yml`**:

1. installs `requirements-dev.txt` and runs the **21 tests**
2. builds the **Docker image**
3. starts the container and hits **`/healthz`** — if the image is broken, the build goes red

The deployment itself is described in **`render.yaml`** (runtime, plan, region, health check path,
all environment variables), so the service can be recreated from the repo instead of clicked together
by hand. Import it at `dashboard.render.com/blueprints`.

---

## ☁️ Deploy on AWS (Terraform)

`infra/` contains a real Terraform module: ECR image repository, ECS Fargate service behind an
Application Load Balancer, two security groups, two IAM roles and a CloudWatch log group.

```bash
cd infra
terraform init && terraform validate && terraform plan   # nothing is charged at this stage
```

> ✅ **Validated:** `terraform init` + `terraform validate` pass on Terraform **v1.17.2** with the
> AWS provider **v5.100.0**; `.terraform.lock.hcl` is committed so the provider version is pinned.
>
> ⚠️ **Not applied yet** — no AWS account. Validated is not the same as deployed: it proves the
> configuration is syntactically correct and internally consistent, not that the resources exist.
> Read `infra/README.md` first: the ALB alone costs roughly **$16-18/month**, which free tier does
> not cover. `terraform destroy` when you finish.

The free, always-on deployment remains the Render one linked at the top.

---

## 🔌 Endpoints

| Route | What it does |
|:--|:--|
| `POST /v1/chat` | the gateway — tags, prices and stores one model call |
| `GET /dashboard` | spend overview: totals, today vs budget, by agent / task / model |
| `GET /playground` · `POST /playground` | a form to send a test call — response, cost and tokens, saved like a real call |
| `GET /users` · `GET /users/{id}` | per-user spend, then one user's agents, tasks and calls |
| `GET /keys` · `POST /keys` · `POST /keys/revoke` | manage API keys |
| `GET /export/calls.csv` · `GET /export/summary.csv` | download raw rows / agent summary |
| `GET /api/stats` | everything above as JSON |
| `GET /healthz` | liveness probe |

```bash
# authenticated call
curl -X POST https://agentcost-sb3q.onrender.com/v1/chat \
  -H "Content-Type: application/json" -H "X-API-Key: ac_yourkey" \
  -d '{"prompt":"hi","agent":"support-bot","task":"triage"}'
```

---

## 🗂️ Files

| File | What it does | Status |
|:--|:--|:--|
| `app.py` | FastAPI gateway + server-rendered dashboard | ✅ |
| `db.py` | SQLite schema, insert, totals, breakdown queries | ✅ |
| `pricing.py` | Model price table + cost / token helpers | ✅ |
| `seed.py` | Generates realistic demo traffic | ✅ |
| `architecture.png` | Diagram used in this README | ✅ |
| `dashboard.png` | Screenshot used in this README | ✅ |
| `Dockerfile` | Container image for the gateway | ✅ |
| `docker-compose.yml` | Gateway + named volume, one command to run | ✅ |
| `.env.example` | Budget + API key template | ✅ |
| `.dockerignore` | Keeps the image small | ✅ |
| `auth.py` | API key check + per-key rate limiting | ✅ |
| `tests/test_app.py` | 21 tests: cost math, gateway, auth, rate limit, users, export | ✅ |
| `ROADMAP.md` | Phase-by-phase checklist | ✅ |
| `.github/workflows/ci.yml` | CI: pytest + docker build + container smoke test on every push | ✅ |
| `render.yaml` | Render Blueprint — the deployment as code | ✅ |
| `infra/*.tf` | Terraform: ECR, ECS Fargate, ALB, IAM, CloudWatch (not applied) | 🟡 |
| `infra/*.tf` | Terraform: ECR, ECS Fargate, logs, DB | ⬜ next |
| `.github/workflows/ci.yml` | Test + build + push image on every push | ⬜ |

---

## ⚠️ Honest limitations

- **Prototype, not production.** No authentication, no rate limiting, SQLite (single file, single writer).
- **Price table is manual.** Providers change prices; `pricing.py` must be updated by hand.
- **Token counts from the provider.** For the mock provider they are estimated (~4 chars per token), not exact.
- **Single process.** Not built for concurrent writes at scale yet — that is what Phase 3 (RDS) fixes.
- **Docker image not tested on ARM/Windows containers** — only `linux/amd64` with python:3.12-slim.
- **Free-tier hosting** — the Render instance sleeps when idle, and its disk is ephemeral, so stored rows can reset on redeploy (auto-seed refills the demo data).

---

## 🗺️ Roadmap

- [x] Gateway + cost calculator + SQLite logging
- [x] Dashboard: totals, per-agent / per-task / per-model breakdown, budget alert
- [x] Offline mock provider (runs with zero API keys)
- [x] `Dockerfile` + `docker-compose.yml` + `.env.example`
- [x] 21 tests: cost math, gateway, tagging, budget flag, auth, rate limit, users, CSV export
- [x] GitHub Actions CI: pytest + docker build + smoke test
- [x] `render.yaml` blueprint (deployment as code)
- [x] Live public deployment (Render, Docker)
- [x] Terraform module for AWS (ECR + ECS Fargate + ALB + logs) — written, not applied
- [ ] Apply it on a real AWS account and add the screenshot
- [x] API keys + rate limiting
- [x] Per-user drilldown page and CSV export
- [x] `/healthz` health endpoint
- [ ] Weekly email digest of the biggest cost movers

---

## 👩‍💻 Author

**Khushi Yadav** — B.Tech CSE (AI & ML), Lucknow · Cloud + AI/ML
[GitHub](https://github.com/khushiyadav-Dev) · [LinkedIn](https://www.linkedin.com/in/khushi-yadav-6417213a7)

<sub>Built to answer one question every team asks too late: where did the token budget actually go?</sub>
