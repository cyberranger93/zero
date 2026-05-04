#!/usr/bin/env python3
"""
ZERO — Autonomous Bounty Hunter
Capital: $0. No API keys. No cloud credits. Just earns.

github.com/cyberranger93/zero
"""

import json
import os
import re
import shutil
import sqlite3
import subprocess
import time
from datetime import datetime
from pathlib import Path

import requests

# ── Config ────────────────────────────────────────────────────────────────────
MODEL      = os.getenv("ZERO_MODEL", "deepseek-r1:8b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
WORK_DIR   = Path.home() / ".zero" / "work"
DB_PATH    = Path.home() / ".zero" / "zero.db"
ROOT_DIR   = Path(__file__).parent
EARNINGS   = ROOT_DIR / "EARNINGS.md"
SLEEP_SEC  = int(os.getenv("ZERO_SLEEP", "300"))
MIN_USD    = int(os.getenv("ZERO_MIN_USD", "25"))

SKIP_REPOS = {"moorcheh-ai/memanto"}  # already submitted

SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts (
    id         TEXT PRIMARY KEY,
    repo       TEXT NOT NULL,
    issue_num  INTEGER NOT NULL,
    title      TEXT NOT NULL,
    bounty_usd INTEGER NOT NULL,
    pr_url     TEXT,
    status     TEXT DEFAULT 'pending',
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
"""

# ── Helpers ───────────────────────────────────────────────────────────────────
def shell(cmd: str, cwd: str = None, timeout: int = 60) -> tuple[int, str, str]:
    r = subprocess.run(
        cmd, shell=True, capture_output=True, text=True,
        cwd=cwd, timeout=timeout
    )
    return r.returncode, r.stdout.strip(), r.stderr.strip()

def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}")

def init_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    conn.commit()
    return conn

# ── LLM — 100% local Ollama, zero cost ───────────────────────────────────────
def think(prompt: str, system: str = "", max_tokens: int = 2048) -> str:
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "system": system or "You are a precise software engineer. Be concise and accurate.",
        "stream": False,
        "options": {"temperature": 0.1, "num_predict": max_tokens},
    }
    try:
        r = requests.post(f"{OLLAMA_URL}/api/generate", json=payload, timeout=180)
        r.raise_for_status()
        raw = r.json().get("response", "").strip()
        # Strip deepseek-r1 <think>...</think> tags
        raw = re.sub(r"<think>[\s\S]*?</think>", "", raw).strip()
        return raw
    except Exception as e:
        return f"ERROR: {e}"

# ── Bounty Hunting ────────────────────────────────────────────────────────────
def gh_search_bounties() -> list[dict]:
    results = []
    for label in ["bounty", "reward", "💰bounty"]:
        code, out, _ = shell(
            f'gh search issues --label "{label}" --state open --limit 30 '
            f'--json title,url,repository,labels,body,number',
            timeout=30
        )
        if code == 0 and out:
            try:
                results.extend(json.loads(out))
            except Exception:
                pass
    return results

def issuehunt_bounties() -> list[dict]:
    try:
        r = requests.get(
            "https://issuehunt.io/api/v1/issues?state=open&sort=funded&limit=30",
            timeout=15, headers={"Accept": "application/json"}
        )
        if r.status_code == 200:
            data = r.json()
            items = data.get("data", data) if isinstance(data, dict) else data
            normalized = []
            for b in (items if isinstance(items, list) else []):
                repo = b.get("repo_full_name", "")
                normalized.append({
                    "title": b.get("title", ""),
                    "body": b.get("body", ""),
                    "number": b.get("number", 0),
                    "repository": {"nameWithOwner": repo},
                    "_usd": int(b.get("funded_sum", 0)),
                })
            return normalized
    except Exception:
        pass
    return []

def algora_bounties() -> list[dict]:
    try:
        r = requests.get(
            "https://console.algora.io/api/bounties?status=open&limit=30",
            timeout=15, headers={"Accept": "application/json"}
        )
        if r.status_code == 200:
            data = r.json()
            items = data.get("data", data) if isinstance(data, dict) else data
            normalized = []
            for b in (items if isinstance(items, list) else []):
                normalized.append({
                    "title": b.get("issue", {}).get("title", b.get("title", "")),
                    "body": b.get("issue", {}).get("body", ""),
                    "number": b.get("issue", {}).get("number", 0),
                    "repository": {
                        "nameWithOwner": b.get("issue", {}).get("repo", {}).get("nameWithOwner", "")
                    },
                    "_usd": b.get("amount", 0),
                })
            return normalized
    except Exception:
        pass
    return []

def extract_usd(text: str) -> int:
    text = text or ""
    for pat in [r'\$\s*(\d+)', r'(\d+)\s*(?:USD|usd|dollars?)', r'(?:bounty|reward)[:\s]+\$?(\d+)']:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            val = int(m.group(1))
            if 5 <= val <= 50000:
                return val
    return 0

def already_attempted(conn: sqlite3.Connection, key: str) -> bool:
    row = conn.execute("SELECT 1 FROM attempts WHERE id=?", (key,)).fetchone()
    return row is not None

def score_issue(title: str, body: str, repo: str) -> float:
    prompt = f"""Rate solvability for an autonomous coding agent (0.0–1.0).

Repo: {repo}
Title: {title}
Body (first 800 chars): {(body or '')[:800]}

Criteria:
1.0 = Clear bug, small change, Python/JS/TS/Go, has reproduction steps
0.7 = Clear requirements, medium complexity
0.4 = Vague OR complex algorithm OR niche language
0.1 = Needs domain expertise or architectural overhaul

Reply with ONLY a decimal number like 0.8"""
    resp = think(prompt, max_tokens=10)
    try:
        return min(max(float(re.search(r'[\d.]+', resp).group()), 0.0), 1.0)
    except Exception:
        return 0.0

def pick_target(conn: sqlite3.Connection, candidates: list[dict]) -> dict | None:
    log(f"  Scoring {len(candidates)} candidates...")
    scored = []

    for issue in candidates:
        repo = issue.get("repository", {}).get("nameWithOwner", "")
        num  = issue.get("number", 0)
        if not repo or not num:
            continue
        if repo in SKIP_REPOS:
            continue

        key = f"{repo}#{num}"
        if already_attempted(conn, key):
            continue

        title = issue.get("title", "")
        body  = issue.get("body") or ""
        usd   = issue.get("_usd") or extract_usd(title + " " + body)
        if usd < MIN_USD:
            continue

        score = score_issue(title, body, repo)
        if score < 0.6:
            continue

        priority = score * (usd ** 0.5)
        scored.append({**issue, "_repo": repo, "_num": num, "_usd": usd, "_score": score, "_priority": priority})
        log(f"    [{score:.1f}] ${usd:>4} {repo}#{num}: {title[:55]}")

    if not scored:
        return None
    scored.sort(key=lambda x: x["_priority"], reverse=True)
    return scored[0]

# ── Solver ────────────────────────────────────────────────────────────────────
def detect_base_branch(repo_dir: str) -> str:
    for branch in ["main", "master", "dev", "develop"]:
        code, _, _ = shell(f"git show-ref --verify refs/remotes/origin/{branch}", cwd=repo_dir)
        if code == 0:
            return branch
    return "main"

def read_codebase(repo_dir: str, issue_title: str, issue_body: str) -> str:
    # Step 1: get directory tree (shallow)
    code, tree, _ = shell(
        'git ls-files --others --cached --exclude-standard | head -80',
        cwd=repo_dir
    )
    files = [f.strip() for f in tree.splitlines() if f.strip()]

    # Step 2: ask LLM which files to read
    prompt = f"""Issue: {issue_title}
Description: {(issue_body or '')[:600]}

Available files:
{chr(10).join(files[:60])}

List up to 6 file paths most likely to need changing to fix this issue.
One path per line. Only paths from the list above. Nothing else."""

    resp = think(prompt, max_tokens=200)
    to_read = [line.strip().lstrip("- ").strip() for line in resp.splitlines() if line.strip()]

    # Step 3: read them
    chunks = []
    for rel in to_read[:6]:
        p = Path(repo_dir) / rel
        if p.exists() and p.is_file():
            try:
                content = p.read_text(encoding="utf-8", errors="ignore")
                chunks.append(f"=== {rel} ===\n{content[:3000]}")
            except Exception:
                pass

    return "\n\n".join(chunks)

def generate_fix(title: str, body: str, context: str) -> dict | None:
    prompt = f"""Fix this GitHub issue.

Issue: {title}
Description: {(body or '')[:1500]}

Current code:
{context[:6000]}

Respond with ONLY a JSON object mapping file paths to complete new file content.
Make the minimal change that fixes the bug. Do not add features.

Example format:
{{
  "src/utils.py": "...complete file content...",
  "tests/test_utils.py": "...complete file content..."
}}"""

    resp = think(prompt, system="Output only valid JSON. No explanation.", max_tokens=3000)

    # Extract JSON block
    for pattern in [r'\{[\s\S]+\}', r'```json\s*([\s\S]+?)\s*```', r'```\s*([\s\S]+?)\s*```']:
        m = re.search(pattern, resp)
        if m:
            candidate = m.group(1) if m.lastindex else m.group()
            try:
                result = json.loads(candidate)
                if isinstance(result, dict) and result:
                    return result
            except Exception:
                pass
    return None

def submit_pr(issue: dict, fix: dict, repo_dir: str, base: str) -> str | None:
    repo  = issue["_repo"]
    num   = issue["_num"]
    title = issue.get("title", "")[:70]

    branch = f"zero/fix-{num}"

    # Apply files
    for rel, content in fix.items():
        p = Path(repo_dir) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    # Branch + commit
    shell(f"git checkout -B {branch}", cwd=repo_dir)
    shell("git add -A", cwd=repo_dir)
    code, _, err = shell(f'git commit -m "fix: resolve #{num} — {title}"', cwd=repo_dir)
    if code != 0:
        log(f"  Commit failed: {err}")
        return None

    # Get GH username
    _, username, _ = shell("gh api user --jq '.login'")
    username = username.strip()

    # Push
    code, _, err = shell(f"git push -u origin {branch} --force", cwd=repo_dir, timeout=60)
    if code != 0:
        log(f"  Push failed: {err}")
        return None

    # PR body
    changed = "\n".join(f"- `{f}`" for f in fix)
    pr_body = f"""Fixes #{num}

## What changed

{changed}

## Summary

{think(f"Write 2-sentence PR description for: {title}", max_tokens=100)}

---
*Submitted by [ZERO](https://github.com/cyberranger93/zero) — autonomous bounty agent, $0 starting capital*"""

    body_file = Path(repo_dir) / ".zero_pr.md"
    body_file.write_text(pr_body, encoding="utf-8")

    code, out, err = shell(
        f'gh pr create --repo {repo} --base {base} '
        f'--head "{username}:{branch}" '
        f'--title "fix: {title}" '
        f'--body-file {body_file}',
        cwd=repo_dir, timeout=30
    )

    if code == 0:
        return out.strip()
    log(f"  PR create failed: {err}")
    return None

def solve(conn: sqlite3.Connection, issue: dict) -> bool:
    repo  = issue["_repo"]
    num   = issue["_num"]
    usd   = issue["_usd"]
    title = issue.get("title", "")
    key   = f"{repo}#{num}"

    log(f"\n→ TARGET: {repo}#{num} (${usd}) — {title}")

    # Record attempt immediately so we don't retry on crash
    conn.execute(
        "INSERT OR IGNORE INTO attempts (id, repo, issue_num, title, bounty_usd) VALUES (?,?,?,?,?)",
        (key, repo, num, title, usd)
    )
    conn.commit()

    # Get full issue body
    code, raw, _ = shell(f"gh issue view {num} --repo {repo} --json body,title", timeout=20)
    if code == 0:
        try:
            data = json.loads(raw)
            issue["body"] = data.get("body", issue.get("body", ""))
            issue["title"] = data.get("title", title)
        except Exception:
            pass

    # Fork + clone
    repo_name = repo.split("/")[-1]
    repo_dir  = str(WORK_DIR / repo_name)
    if Path(repo_dir).exists():
        shutil.rmtree(repo_dir)

    _, username, _ = shell("gh api user --jq '.login'")
    username = username.strip()

    shell(f"gh repo fork {repo} --clone=false", timeout=30)
    code, _, err = shell(f"gh repo clone {username}/{repo_name} {repo_dir}", timeout=90)
    if code != 0:
        log(f"  Clone failed: {err}")
        return False

    # Track upstream
    shell(f"git remote add upstream https://github.com/{repo}.git", cwd=repo_dir)
    shell("git fetch upstream --depth=1", cwd=repo_dir, timeout=60)
    base = detect_base_branch(repo_dir)
    shell(f"git checkout {base}", cwd=repo_dir)
    shell(f"git reset --hard upstream/{base}", cwd=repo_dir)

    # Read relevant code
    log("  Reading codebase...")
    context = read_codebase(repo_dir, issue.get("title", ""), issue.get("body", ""))
    if not context:
        log("  No relevant files found — skipping")
        return False

    # Generate fix
    log("  Generating fix...")
    fix = generate_fix(issue.get("title", ""), issue.get("body", ""), context)
    if not fix:
        log("  Could not generate fix — skipping")
        return False

    log(f"  Files to patch: {list(fix.keys())}")

    # Submit
    pr_url = submit_pr(issue, fix, repo_dir, base)
    if pr_url:
        conn.execute("UPDATE attempts SET status='submitted', pr_url=? WHERE id=?", (pr_url, key))
        conn.commit()
        write_earnings(conn)
        log(f"  ✓ PR: {pr_url}")
        return True

    return False

# ── Earnings Log ──────────────────────────────────────────────────────────────
def write_earnings(conn: sqlite3.Connection):
    rows = conn.execute(
        "SELECT repo, issue_num, title, bounty_usd, pr_url, status, created_at "
        "FROM attempts WHERE status != 'pending' ORDER BY created_at DESC"
    ).fetchall()

    total_sub  = sum(r["bounty_usd"] for r in rows if r["status"] in ("submitted", "merged", "paid"))
    total_paid = sum(r["bounty_usd"] for r in rows if r["status"] == "paid")

    emoji = {"submitted": "⏳", "merged": "✅", "paid": "💰", "rejected": "❌"}

    lines = [
        "# ZERO — Earnings Log",
        "",
        f"**Submitted:** ${total_sub}  |  **Paid:** ${total_paid}",
        f"*Updated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')} by ZERO autonomously*",
        "",
        "| Date | Repo | Issue | Bounty | Status | PR |",
        "|------|------|-------|--------|--------|----|",
    ]
    for r in rows:
        icon = emoji.get(r["status"], "❓")
        pr   = f"[view]({r['pr_url']})" if r["pr_url"] else "—"
        lines.append(
            f"| {r['created_at'][:10]} | `{r['repo']}` | #{r['issue_num']} "
            f"| ${r['bounty_usd']} | {icon} {r['status']} | {pr} |"
        )

    EARNINGS.write_text("\n".join(lines) + "\n", encoding="utf-8")

# ── Main Loop ─────────────────────────────────────────────────────────────────
def main():
    print()
    print("╔══════════════════════════════════════════════════╗")
    print("║  ZERO — Autonomous Bounty Hunter                 ║")
    print("║  Capital: $0  |  Model: local  |  No API keys   ║")
    print("╚══════════════════════════════════════════════════╝")
    print()

    conn  = init_db()
    cycle = 0

    # Seed earnings log with existing ORACLE work
    conn.execute(
        "INSERT OR IGNORE INTO attempts (id, repo, issue_num, title, bounty_usd, pr_url, status) "
        "VALUES (?,?,?,?,?,?,?)",
        ("moorcheh-ai/memanto#37", "moorcheh-ai/memanto", 37,
         "CrewAI + Memanto persistent memory integration", 100,
         "https://github.com/moorcheh-ai/memanto/pull/377", "submitted")
    )
    conn.commit()
    write_earnings(conn)

    while True:
        cycle += 1
        log(f"Cycle {cycle} — hunting bounties...")

        candidates = []
        candidates.extend(gh_search_bounties())
        candidates.extend(algora_bounties())
        candidates.extend(issuehunt_bounties())

        # Deduplicate by repo+num
        seen = set()
        unique = []
        for c in candidates:
            repo = c.get("repository", {}).get("nameWithOwner", "")
            num  = c.get("number", 0)
            k    = f"{repo}#{num}"
            if k not in seen and repo and num:
                seen.add(k)
                unique.append(c)

        log(f"  {len(unique)} unique open bounties found")

        target = pick_target(conn, unique)
        if target:
            solve(conn, target)
        else:
            log("  No solvable target this cycle")

        log(f"  Sleeping {SLEEP_SEC}s...\n")
        time.sleep(SLEEP_SEC)

if __name__ == "__main__":
    main()
