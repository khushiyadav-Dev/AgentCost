<div align="center">

# 💰 AgentCost

### Know which agent is burning your LLM budget — per agent, per task, per user.

**A self-hosted gateway + dashboard for LLM cost attribution.**

[![Live Demo](https://img.shields.io/badge/%E2%96%B6%20LIVE%20DEMO-agentcost--sb3q.onrender.com-00D2FF?style=for-the-badge&logo=render&logoColor=black)](https://agentcost-sb3q.onrender.com/dashboard)
![Status](https://img.shields.io/badge/status-live%20%C2%B7%20in%20progress-f0a500?style=for-the-badge)
![Phase](https://img.shields.io/badge/phase-3%20of%204%20·%20live-00D2FF?style=for-the-badge)
![Tests](https://img.shields.io/badge/tests-12%20passing-34d399?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

<img src="architecture.png" alt="AgentCost architecture" width="100%" />

</div>

---

## 📍 Project status

**Where it stands:** Phase 1-3 are done. The gateway, cost engine and dashboard work locally and in Docker, 12 tests pass, and the app is **live on Render** — click the demo badge above. Still a prototype: no auth, SQLite, single process. Next up: Terraform on AWS + hardening.

| Phase | What | Status |
|:--|:--|:--|
| **1 · Local MVP** | FastAPI gateway · cost engine · SQLite logging · dashboard · budget alert · offline mock provider | ✅ **done** |
| **2 · Containerise + test** | `Dockerfile` · `docker-compose.yml` · healthcheck · env config · 12 pytest tests | ✅ **done** |
| **3 · Live deploy** | Render (Docker build) · public URL · auto-seed demo data · 1m 34s first build | ✅ **done** |
| **4 · Cloud + harden** | Terraform on AWS (ECR + ECS Fargate + RDS) · CI image push · API keys per tenant · per-user page · CSV export | 🚧 **next** |

Progress detail lives in [ROADMAP.md](ROADMAP.md). Last updated: **28 Nov 2026**.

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
| `tests/test_app.py` | 12 tests: cost math, gateway contract, dashboard | ✅ |
| `ROADMAP.md` | Phase-by-phase checklist | ✅ |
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
- [x] 12 tests: cost math, gateway contract, tagging, budget flag, dashboard render
- [ ] GitHub Actions CI (lint + tests on push)
- [x] Live public deployment (Render, Docker)
- [ ] Terraform deploy on AWS (ECS Fargate + RDS) with a public URL
- [ ] API keys per tenant + rate limiting
- [ ] Per-user drilldown page and CSV export
- [ ] Weekly email digest of the biggest cost movers

---

## 👩‍💻 Author

**Khushi Yadav** — B.Tech CSE (AI & ML), Lucknow · Cloud + AI/ML
[GitHub](https://github.com/khushiyadav-Dev) · [LinkedIn](https://www.linkedin.com/in/khushi-yadav-6417213a7)

<sub>Built to answer one question every team asks too late: where did the token budget actually go?</sub>













<div align="center">

# 💰 AgentCost

### Know which agent is burning your LLM budget — per agent, per task, per user.

**A self-hosted gateway + dashboard for LLM cost attribution.**

![Status](https://img.shields.io/badge/status-in%20progress-f0a500?style=for-the-badge)
![Phase](https://img.shields.io/badge/phase-2%20of%204%20·%20containerised-00D2FF?style=for-the-badge)
![Tests](https://img.shields.io/badge/tests-12%20passing-34d399?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

<img src="architecture.png" alt="AgentCost architecture" width="100%" />

</div>

---

## 📍 Project status

**Where it stands:** Phase 1 and 2 are done — the gateway, cost engine, storage and dashboard work locally, the whole thing runs in Docker with one command, and 12 tests pass. Nothing is deployed to the cloud yet.

| Phase | What | Status |
|:--|:--|:--|
| **1 · Local MVP** | FastAPI gateway · cost engine · SQLite logging · dashboard · budget alert · offline mock provider | ✅ **done** |
| **2 · Containerise + test** | `Dockerfile` · `docker-compose.yml` · healthcheck · env config · 12 pytest tests | ✅ **done** |
| **3 · Deploy on AWS** | Terraform (ECR + ECS Fargate + RDS) · live public URL · CloudWatch logs · CI image push | 🚧 **next** |
| **4 · Harden** | API keys per tenant · rate limiting · per-user drilldown · CSV export · email digest | ⬜ not started |

Progress detail lives in [ROADMAP.md](ROADMAP.md). Last updated: **25 Nov 2026**.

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
| `tests/test_app.py` | 12 tests: cost math, gateway contract, dashboard | ✅ |
| `ROADMAP.md` | Phase-by-phase checklist | ✅ |
| `infra/*.tf` | Terraform: ECR, ECS Fargate, logs, DB | ⬜ next |
| `.github/workflows/ci.yml` | Test + build + push image on every push | ⬜ |

---

## ⚠️ Honest limitations

- **Prototype, not production.** No authentication, no rate limiting, SQLite (single file, single writer).
- **Price table is manual.** Providers change prices; `pricing.py` must be updated by hand.
- **Token counts from the provider.** For the mock provider they are estimated (~4 chars per token), not exact.
- **Single process.** Not built for concurrent writes at scale yet — that is what Phase 3 (RDS) fixes.
- **Docker image not tested on ARM/Windows containers** — only `linux/amd64` with python:3.12-slim.

---

## 🗺️ Roadmap

- [x] Gateway + cost calculator + SQLite logging
- [x] Dashboard: totals, per-agent / per-task / per-model breakdown, budget alert
- [x] Offline mock provider (runs with zero API keys)
- [x] `Dockerfile` + `docker-compose.yml` + `.env.example`
- [x] 12 tests: cost math, gateway contract, tagging, budget flag, dashboard render
- [ ] GitHub Actions CI (lint + tests on push)
- [ ] Terraform deploy on AWS (ECS Fargate + RDS) with a public URL
- [ ] API keys per tenant + rate limiting
- [ ] Per-user drilldown page and CSV export
- [ ] Weekly email digest of the biggest cost movers

---

## 👩‍💻 Author

**Khushi Yadav** — B.Tech CSE (AI & ML), Lucknow · Cloud + AI/ML
[GitHub](https://github.com/khushiyadav-Dev) · [LinkedIn](https://www.linkedin.com/in/khushi-yadav-6417213a7)

<sub>Built to answer one question every team asks too late: where did the token budget actually go?</sub>
