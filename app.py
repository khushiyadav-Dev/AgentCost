"""AgentCost — per-agent LLM cost attribution.

Run:
    pip install -r requirements.txt
    python seed.py                 # optional: demo data so the dashboard is not empty
    uvicorn app:app --reload
    open http://127.0.0.1:8000/dashboard

Every call goes through POST /v1/chat. The gateway tags it with agent / user / task,
prices it, stores it, and the dashboard shows where the money actually goes.
"""

import json
import os
import time
import urllib.request
from datetime import datetime, timezone

import csv
import io

from fastapi import FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel

import auth
import db
from pricing import DEFAULT_MODEL, cost_usd, estimate_tokens

BUDGET_USD = float(os.getenv("AGENTCOST_BUDGET", "5.00"))   # daily budget
app = FastAPI(title="AgentCost", version="0.1.0")
db.init_db()

# A fresh deployment has an empty database — fill it with demo traffic so the
# dashboard is not blank on first visit. Set AGENTCOST_AUTOSEED=0 to disable.
if os.getenv("AGENTCOST_AUTOSEED", "1") != "0" and db.totals()["calls"] == 0:
    from seed import seed_demo
    seed_demo(quiet=True)


# ----------------------------------------------------------------- models
class ChatRequest(BaseModel):
    prompt: str
    agent: str = "default-agent"
    user_id: str = "anonymous"
    task: str = "general"
    model: str = DEFAULT_MODEL


# ----------------------------------------------------------------- providers
def call_provider(model: str, prompt: str) -> tuple[str, int, int]:
    """Returns (text, prompt_tokens, completion_tokens).

    No API key? A deterministic mock answers, so the whole pipeline is testable
    offline. With GEMINI_API_KEY or OPENAI_API_KEY set, the real model is called.
    """
    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    if gemini_key and model.startswith("gemini"):
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               f"{model}:generateContent?key={gemini_key}")
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
        req = urllib.request.Request(url, data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        usage = data.get("usageMetadata", {})
        return (text,
                int(usage.get("promptTokenCount", estimate_tokens(prompt))),
                int(usage.get("candidatesTokenCount", estimate_tokens(text))))

    if openai_key and model.startswith("gpt"):
        body = json.dumps({"model": model,
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {openai_key}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return (text,
                int(usage.get("prompt_tokens", estimate_tokens(prompt))),
                int(usage.get("completion_tokens", estimate_tokens(text))))

    # ---- mock provider (no key needed) ----
    words = prompt.split()
    answer = ("This is a mock response from AgentCost. Your prompt had "
              f"{len(words)} words and was tagged to agent '{'mock'}'.")
    return answer, estimate_tokens(prompt), estimate_tokens(answer)


# ----------------------------------------------------------------- routes
@app.api_route("/", methods=["GET", "HEAD"])
def root():
    return RedirectResponse("/dashboard")


@app.get("/healthz")
def healthz():
    """Cheap liveness probe — used by Render, Docker and Kubernetes."""
    t = db.totals()
    return {"status": "ok", "calls": t["calls"], "spend_usd": round(t["spend"], 4)}


@app.post("/v1/chat")
def chat(req: ChatRequest, request: Request,
         x_api_key: str | None = Header(default=None, alias="X-API-Key")):
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="prompt is empty")

    client_ip = request.client.host if request.client else "unknown"
    try:
        identity = auth.check(x_api_key, client_ip)
    except auth.AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc

    started = time.time()
    try:
        text, p_tok, c_tok = call_provider(req.model, req.prompt)
    except Exception as exc:                      # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"provider error: {exc}") from exc
    latency = int((time.time() - started) * 1000)

    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "agent": req.agent, "user_id": req.user_id, "task": req.task,
        "model": req.model, "prompt_tokens": p_tok, "completion_tokens": c_tok,
        "cost_usd": cost_usd(req.model, p_tok, c_tok), "latency_ms": latency,
        "api_key": identity,
    }
    db.insert_call(row)

    over_budget = db.totals()["today"] > BUDGET_USD
    return {"response": text, "cost_usd": round(row["cost_usd"], 6),
            "tokens": {"prompt": p_tok, "completion": c_tok},
            "latency_ms": latency, "over_budget": over_budget}


@app.get("/api/stats")
def stats():
    return {"totals": db.totals(), "budget_usd": BUDGET_USD,
            "by_agent": db.breakdown("agent"),
            "by_task": db.breakdown("task"),
            "by_model": db.breakdown("model"),
            "daily": db.daily(),
            "recent": db.recent()}




# --------------------------------------------------------------- playground
PLAYGROUND_FORM = """
<div class="card" style="margin-bottom:18px">
<form method="post" action="/playground">
  <div class="k" style="margin-bottom:8px">Prompt</div>
  <textarea name="prompt" rows="3" placeholder="Summarise this support ticket about a refund"
    style="width:100%;padding:12px;border-radius:10px;border:1px solid #1e2a44;background:#0b1220;
    color:#e8eefc;font:14px/1.5 inherit;resize:vertical"></textarea>
  <div style="display:flex;gap:10px;margin-top:12px;flex-wrap:wrap">
    <label style="flex:1;min-width:140px"><span class="k">Agent</span>
      <input name="agent" value="support-bot" style="width:100%;padding:9px 11px;border-radius:10px;
        border:1px solid #1e2a44;background:#0b1220;color:#e8eefc"></label>
    <label style="flex:1;min-width:140px"><span class="k">Task</span>
      <input name="task" value="ticket-triage" style="width:100%;padding:9px 11px;border-radius:10px;
        border:1px solid #1e2a44;background:#0b1220;color:#e8eefc"></label>
    <label style="flex:1;min-width:120px"><span class="k">User</span>
      <input name="user_id" value="u_101" style="width:100%;padding:9px 11px;border-radius:10px;
        border:1px solid #1e2a44;background:#0b1220;color:#e8eefc"></label>
    <label style="flex:1;min-width:160px"><span class="k">Model</span>
      <select name="model" style="width:100%;padding:9px 11px;border-radius:10px;
        border:1px solid #1e2a44;background:#0b1220;color:#e8eefc">
        <option value="mock-1">mock-1 (free, no key)</option>
        <option value="gpt-4o-mini">gpt-4o-mini</option>
        <option value="gemini-2.0-flash">gemini-2.0-flash</option>
        <option value="gpt-4o">gpt-4o (expensive)</option>
      </select></label>
  </div>
  <button class="btn primary" style="margin-top:14px">Send this call →</button>
</form>
</div>
"""


@app.get("/playground", response_class=HTMLResponse)
def playground():
    body = (PLAYGROUND_FORM +
            "<p class='sub'>This posts to the same <code>/v1/chat</code> gateway the API uses. "
            "Every call you send here appears on the dashboard immediately — refresh it after.</p>"
            "<h2>Latest calls from the playground</h2>" + playground_recent())
    return page("Playground", body)


def playground_recent(limit: int = 8) -> str:
    rows = [r for r in db.recent(60) if r.get("api_key") == "playground"][:limit]
    if not rows:
        return "<table><tr><td style='color:#8b9bb4'>No playground calls yet — send one above.</td></tr></table>"
    body = "".join(
        f"<tr><td>{r['ts'][11:19]}</td><td>{r['agent']}</td><td>{r['task']}</td>"
        f"<td>{r['model']}</td><td class='n'>{r['prompt_tokens'] + r['completion_tokens']:,}</td>"
        f"<td class='n'>{money(r['cost_usd'])}</td></tr>" for r in rows)
    return ("<table><tr><th>Time</th><th>Agent</th><th>Task</th><th>Model</th>"
            f"<th class='n'>Tokens</th><th class='n'>Cost</th></tr>{body}</table>")


@app.post("/playground", response_class=HTMLResponse)
def playground_send(prompt: str = Form(""), agent: str = Form("support-bot"),
                    task: str = Form("ticket-triage"), user_id: str = Form("u_101"),
                    model: str = Form("mock-1")):
    if not prompt.strip():
        return page("Playground", PLAYGROUND_FORM +
                    "<div class='card warn'>Prompt khaali hai — kuch likho.</div>")

    started = time.time()
    try:
        text, p_tok, c_tok = call_provider(model, prompt)
        err = None
    except Exception as exc:                       # noqa: BLE001
        text, p_tok, c_tok, err = "", 0, 0, str(exc)
    latency = int((time.time() - started) * 1000)

    if err is None:
        db.insert_call({
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "agent": agent or "playground", "user_id": user_id or "anonymous",
            "task": task or "general", "model": model,
            "prompt_tokens": p_tok, "completion_tokens": c_tok,
            "cost_usd": cost_usd(model, p_tok, c_tok), "latency_ms": latency,
            "api_key": "playground",
        })

    if err:
        result = f"<div class='card warn'><div class='k'>Provider error</div><div class='v' style='font-size:15px'>{err}</div></div>"
    else:
        cost = cost_usd(model, p_tok, c_tok)
        result = f"""
<div class="cards" style="margin-bottom:16px">
  <div class="card"><div class="k">Cost of this call</div><div class="v">{money(cost)}</div></div>
  <div class="card"><div class="k">Tokens</div><div class="v">{p_tok + c_tok:,}</div>
    <div class="k" style="margin-top:6px">prompt {p_tok} · completion {c_tok}</div></div>
  <div class="card"><div class="k">Latency</div><div class="v">{latency} ms</div></div>
  <div class="card"><div class="k">Model</div><div class="v" style="font-size:17px">{model}</div></div>
</div>
<div class="card" style="margin-bottom:16px">
  <div class="k">Response</div>
  <div style="margin-top:8px;font-size:15px;line-height:1.6">{text}</div>
</div>"""

    body = (result + PLAYGROUND_FORM +
            "<p class='sub'>Row saved to <code>calls</code> with <code>api_key = playground</code>. "
            "Dashboard pe jaake dekho — numbers badh gaye honge.</p>"
            "<h2>Latest calls from the playground</h2>" + playground_recent())
    return page("Playground", body)


# ------------------------------------------------------------------- users
def page(title: str, body: str) -> str:
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{title} — AgentCost</title><style>{CSS}</style></head><body><div class="wrap">
<h1>AgentCost</h1>
<div class="sub">{title}</div>
{NAV}
{body}
</div></body></html>"""


@app.get("/users", response_class=HTMLResponse)
def users_page():
    rows = db.by_user(50)
    if rows:
        body = "".join(
            f"<tr><td><a href='/users/{r['name']}'>{r['name']}</a></td>"
            f"<td class='n'>{r['calls']}</td><td class='n'>{r['tokens']:,}</td>"
            f"<td class='n'>{money(r['spend'])}</td><td>{r['last_seen'][:16].replace('T', ' ')}</td></tr>"
            for r in rows)
    else:
        body = "<tr><td colspan='5' style='color:#8b9bb4'>No users yet — send a call to /v1/chat</td></tr>"
    return page("Users", f"""<table>
<tr><th>User</th><th class="n">Calls</th><th class="n">Tokens</th><th class="n">Spend</th><th>Last seen</th></tr>
{body}</table>""")


@app.get("/users/{user_id}", response_class=HTMLResponse)
def user_page(user_id: str):
    d = db.user_detail(user_id)
    h = d["head"]
    if not h["calls"]:
        return page("User", f"<p class='sub'>No calls for <b>{user_id}</b>.</p>")

    def mini(items, label):
        if not items:
            return "<tr><td colspan='3' style='color:#8b9bb4'>none</td></tr>"
        return "".join(f"<tr><td>{i['name']}</td><td class='n'>{i['calls']}</td>"
                       f"<td class='n'>{money(i['spend'])}</td></tr>" for i in items)

    recent_rows = "".join(
        f"<tr><td>{r['ts'][11:19]}</td><td>{r['agent']}</td><td>{r['task']}</td>"
        f"<td>{r['model']}</td><td class='n'>{r['prompt_tokens'] + r['completion_tokens']:,}</td>"
        f"<td class='n'>{money(r['cost_usd'])}</td></tr>" for r in d["recent"])

    body = f"""<div class="cards">
  <div class="card"><div class="k">Spend</div><div class="v">{money(h['spend'])}</div></div>
  <div class="card"><div class="k">Calls</div><div class="v">{h['calls']:,}</div></div>
  <div class="card"><div class="k">Tokens</div><div class="v">{h['tokens']:,}</div></div>
  <div class="card"><div class="k">Last seen</div><div class="v" style="font-size:16px">{h['last_seen'][:16].replace('T', ' ')}</div></div>
</div>
<h2>By agent</h2>
<table><tr><th>Agent</th><th class="n">Calls</th><th class="n">Spend</th></tr>{mini(d['agents'], 'agents')}</table>
<h2>By task</h2>
<table><tr><th>Task</th><th class="n">Calls</th><th class="n">Spend</th></tr>{mini(d['tasks'], 'tasks')}</table>
<h2>Recent calls</h2>
<table><tr><th>Time</th><th>Agent</th><th>Task</th><th>Model</th>
<th class="n">Tokens</th><th class="n">Cost</th></tr>{recent_rows}</table>"""
    return page(f"User {user_id}", body)


# ------------------------------------------------------------------- keys
@app.get("/keys", response_class=HTMLResponse)
def keys_page(created: str = ""):
    keys = db.list_keys()
    rows = "".join(
        f"<tr><td><code>{k['key'][:12]}…</code></td><td>{k['label']}</td>"
        f"<td class='n'>{k['calls']}</td><td>{k['created_at'][:16].replace('T', ' ')}</td>"
        f"<td>{'active' if k['active'] else 'revoked'}</td>"
        f"<td><form method='post' action='/keys/revoke' style='margin:0'>"
        f"<input type='hidden' name='key' value='{k['key']}'>"
        f"<button class='btn'>Revoke</button></form></td></tr>" for k in keys) or \
        "<tr><td colspan='6' style='color:#8b9bb4'>No keys yet</td></tr>"

    banner = (f"<div class='card' style='margin-bottom:16px'><div class='k'>New key — copy it now</div>"
              f"<div class='v' style='font-size:16px'><code>{created}</code></div></div>") if created else ""

    body = f"""{banner}
<form method="post" action="/keys" style="display:flex;gap:10px;margin-bottom:18px">
  <input name="label" placeholder="key label, e.g. support-bot" style="flex:1;padding:10px 12px;
         border-radius:10px;border:1px solid #1e2a44;background:#0b1220;color:#e8eefc">
  <button class="btn primary">Create key</button>
</form>
<table><tr><th>Key</th><th>Label</th><th class="n">Calls</th><th>Created</th><th>Status</th><th></th></tr>
{rows}</table>
<p class="sub" style="margin-top:18px">Send it as <code>X-API-Key</code>. Auth is enforced only when
<code>AGENTCOST_REQUIRE_KEY=1</code>; otherwise the demo stays open.</p>"""
    return page("API keys", body)


@app.post("/keys")
def create_key(label: str = Form("")):
    key = db.create_key(label)
    return RedirectResponse(f"/keys?created={key}", status_code=303)


@app.post("/keys/revoke")
def revoke_key(key: str = Form(...)):
    db.revoke_key(key)
    return RedirectResponse("/keys", status_code=303)


# ------------------------------------------------------------------- export
@app.get("/export/calls.csv")
def export_calls():
    buf = io.StringIO()
    cols = ["id", "ts", "agent", "user_id", "task", "model", "prompt_tokens",
            "completion_tokens", "cost_usd", "latency_ms", "api_key"]
    w = csv.DictWriter(buf, fieldnames=cols)
    w.writeheader()
    for row in db.all_calls():
        w.writerow({c: row[c] for c in cols})
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=agentcost-calls.csv"})


@app.get("/export/summary.csv")
def export_summary():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["agent", "calls", "tokens", "spend_usd"])
    for r in db.breakdown("agent", limit=1000):
        w.writerow([r["name"], r["calls"], r["tokens"], round(r["spend"], 6)])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=agentcost-summary.csv"})


# ----------------------------------------------------------------- dashboard
CSS = """
:root{--bg:#0b1220;--card:#111a2e;--line:#1e2a44;--ink:#e8eefc;--mut:#8b9bb4;
      --cyan:#22d3ee;--green:#34d399;--amber:#fbbf24;--red:#f87171}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
     font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:26px;margin:0 0 4px}
.sub{color:var(--mut);font-size:14px;margin-bottom:22px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.card .k{color:var(--mut);font-size:12px;letter-spacing:.06em;text-transform:uppercase}
.card .v{font-size:26px;font-weight:700;margin-top:6px}
.bar{height:10px;background:#16213a;border-radius:99px;overflow:hidden;margin-top:10px}
.bar>i{display:block;height:100%;background:linear-gradient(90deg,#22d3ee,#34d399)}
.warn{background:#3a1d1d;border-color:#7f1d1d;color:#fecaca}
h2{font-size:16px;margin:34px 0 10px;color:var(--ink)}
table{width:100%;border-collapse:collapse;background:var(--card);
      border:1px solid var(--line);border-radius:12px;overflow:hidden}
th,td{padding:10px 14px;text-align:left;border-bottom:1px solid var(--line);font-size:14px}
th{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.05em}
tr:last-child td{border-bottom:none}
td.n{text-align:right;font-variant-numeric:tabular-nums}
.spark{display:flex;align-items:flex-end;gap:5px;height:90px;
       background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px}
.spark div{flex:1;background:linear-gradient(180deg,#22d3ee,#1d4ed8);border-radius:4px 4px 0 0;min-height:3px}
.tag{display:inline-block;padding:2px 8px;border-radius:99px;font-size:12px;
     background:#16213a;color:var(--cyan)}
.nav{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 22px}
.nav a{color:#8b9bb4;text-decoration:none;font-size:13px;padding:7px 12px;
       border:1px solid var(--line);border-radius:99px;background:var(--card)}
.nav a:hover{color:#e8eefc;border-color:#22d3ee}
.btn{padding:8px 14px;border-radius:10px;border:1px solid var(--line);background:#16213a;
     color:#e8eefc;font-size:13px;cursor:pointer}
.btn.primary{background:#0e7490;border-color:#22d3ee}
a{color:#22d3ee}
"""



NAV = """<div class="nav">
<a href="/dashboard">Dashboard</a>
<a href="/playground">Playground</a>
<a href="/users">Users</a>
<a href="/keys">API keys</a>
<a href="/export/calls.csv">Download calls.csv</a>
<a href="/export/summary.csv">Download summary.csv</a>
<a href="/healthz">/healthz</a>
</div>"""


def money(x: float) -> str:
    """Small amounts need more decimals — a single cheap call is ~$0.00002."""
    if x < 0.01:
        return f"${x:,.6f}"
    return f"${x:,.4f}" if x < 1 else f"${x:,.2f}"


def rows_html(items, label):
    if not items:
        return f"<tr><td colspan='4' style='color:#8b9bb4'>No {label} yet</td></tr>"
    out = []
    for it in items:
        out.append(
            f"<tr><td><b>{it['name']}</b></td><td class='n'>{it['calls']}</td>"
            f"<td class='n'>{it['tokens']:,}</td><td class='n'>{money(it['spend'])}</td></tr>")
    return "".join(out)


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    t = db.totals()
    agents = db.breakdown("agent")
    tasks = db.breakdown("task")
    models = db.breakdown("model")
    days = db.daily()
    rec = db.recent(10)

    pct = min(100, (t["today"] / BUDGET_USD * 100) if BUDGET_USD else 0)
    over = t["today"] > BUDGET_USD
    peak = max([d["spend"] for d in days], default=0) or 1
    spark = "".join(
        f"<div title='{d['day']}: {money(d['spend'])}' "
        f"style='height:{max(3, d['spend'] / peak * 100):.0f}%'></div>" for d in days)

    recent_rows = "".join(
        f"<tr><td>{r['ts'][11:19]}</td><td>{r['agent']}</td><td>{r['task']}</td>"
        f"<td>{r['model']}</td><td class='n'>{r['prompt_tokens']+r['completion_tokens']:,}</td>"
        f"<td class='n'>{money(r['cost_usd'])}</td></tr>" for r in rec) or \
        "<tr><td colspan='6' style='color:#8b9bb4'>No calls yet — hit POST /v1/chat</td></tr>"

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>AgentCost — dashboard</title><style>{CSS}</style></head><body><div class="wrap">
<h1>AgentCost</h1>
<div class="sub">Where your LLM bill actually goes — per agent, per task, per user.</div>
<div class="sub" style="margin-top:-14px">New here? Open <a href="/playground">Playground</a> and send a test call — the numbers below will move.</div>
{NAV}

<div class="cards">
  <div class="card"><div class="k">Total spend</div><div class="v">{money(t['spend'])}</div></div>
  <div class="card {'warn' if over else ''}"><div class="k">Today</div>
      <div class="v">{money(t['today'])}</div>
      <div class="bar"><i style="width:{pct:.0f}%"></i></div>
      <div class="k" style="margin-top:6px">budget {money(BUDGET_USD)} / day</div></div>
  <div class="card"><div class="k">Calls</div><div class="v">{t['calls']:,}</div></div>
  <div class="card"><div class="k">Tokens</div><div class="v">{t['tokens']:,}</div></div>
</div>

<h2>Daily spend</h2>
<div class="spark">{spark or '<div style="height:100%;background:#16213a;border-radius:6px"></div>'}</div>

<h2>Spend by agent</h2>
<table><tr><th>Agent</th><th class="n">Calls</th><th class="n">Tokens</th><th class="n">Spend</th></tr>
{rows_html(agents, 'agents')}</table>

<h2>Spend by task</h2>
<table><tr><th>Task</th><th class="n">Calls</th><th class="n">Tokens</th><th class="n">Spend</th></tr>
{rows_html(tasks, 'tasks')}</table>

<h2>Spend by model</h2>
<table><tr><th>Model</th><th class="n">Calls</th><th class="n">Tokens</th><th class="n">Spend</th></tr>
{rows_html(models, 'models')}</table>

<h2>Recent calls</h2>
<table><tr><th>Time</th><th>Agent</th><th>Task</th><th>Model</th>
<th class="n">Tokens</th><th class="n">Cost</th></tr>{recent_rows}</table>

<p class="sub" style="margin-top:26px">Try it:
<code>POST /v1/chat {{"prompt": "hello", "agent": "support-bot", "task": "triage"}}</code>
&nbsp;·&nbsp; <span class="tag">/api/stats</span></p>
</div></body></html>"""
