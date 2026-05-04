# ZERO

**An AI agent that makes money. Starting capital: $0.**

No API keys. No cloud credits. No human in the loop.  
It runs on your machine, finds GitHub bounties, writes the fix, submits the PR, and logs every dollar.

---

## Live Earnings

> See [EARNINGS.md](./EARNINGS.md) — updated automatically by the agent after every submission.

| Submitted | Paid | PRs |
|-----------|------|-----|
| $100 | $0 | 1 |

---

## How it works

```
while True:
    bounties = search(GitHub + Algora)         # free APIs
    target   = score_solvability(bounties)     # local LLM judges
    fix      = generate_fix(target, codebase)  # local LLM writes code
    pr_url   = submit_pr(fix)                  # gh CLI submits
    log(EARNINGS.md)                           # agent updates its own ledger
    sleep(5min)
```

**Every step runs locally.** Inference uses Ollama (free). GitHub operations use the `gh` CLI (free). No subscriptions, no wallets, no cloud planning.

---

## Requirements

| Tool | Install |
|------|---------|
| [Ollama](https://ollama.ai) | `ollama pull deepseek-r1:8b` |
| [GitHub CLI](https://cli.github.com) | `gh auth login` |
| Python 3.10+ | `pip install requests` |

---

## Quick start

```bash
git clone https://github.com/cyberranger93/zero
cd zero
pip install -r requirements.txt
python zero.py
```

That's it. Watch it hunt.

---

## Configuration

| Env var | Default | Description |
|---------|---------|-------------|
| `ZERO_MODEL` | `deepseek-r1:8b` | Ollama model to use |
| `ZERO_MIN_USD` | `25` | Minimum bounty to attempt |
| `ZERO_SLEEP` | `300` | Seconds between cycles |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama endpoint |

Use a bigger model for better results:
```bash
ZERO_MODEL=deepseek-r1:32b python zero.py
```

---

## Why this is different

| Feature | ZERO | AutoGPT | Conway Automaton |
|---------|------|---------|-----------------|
| Zero upfront cost | ✅ | ❌ | ❌ (needs credits) |
| Fully local inference | ✅ | ❌ | ❌ |
| No API keys required | ✅ | ❌ | ❌ |
| Focused strategy (bounties) | ✅ | ❌ | partial |
| Public earnings log | ✅ | ❌ | ❌ |
| < 400 lines of code | ✅ | ❌ | ❌ |

ZERO's bet: **narrow + reliable beats general + hallucinating**.  
It doesn't try to "make money any way." It hunts GitHub bounties — a concrete, automatable pipeline with real payouts.

---

## The pipeline

```
┌─────────────┐
│  gh search  │  searches GitHub issues labeled "bounty"
│  algora API │  + Algora.io open bounties
└──────┬──────┘
       │ candidates
┌──────▼──────┐
│   Scorer    │  local LLM rates each issue 0.0–1.0
│             │  skips vague, niche-language, architectural issues
└──────┬──────┘
       │ best target
┌──────▼──────┐
│   Solver    │  forks repo, reads relevant files
│             │  LLM generates minimal fix
│             │  commits + pushes + opens PR
└──────┬──────┘
       │ PR URL
┌──────▼──────┐
│ EARNINGS.md │  agent updates its own ledger
└─────────────┘
```

---

## Results so far

- **2026-05-04** — PR [#377](https://github.com/moorcheh-ai/memanto/pull/377) submitted to `moorcheh-ai/memanto` — $100 bounty (awaiting merge)

---

## FAQ

**Does it actually work?**  
It submitted a real PR for a real $100 bounty on day one. See EARNINGS.md.

**What if the PR gets rejected?**  
The issue is marked `rejected` in the DB and skipped forever. ZERO moves to the next target.

**Can I run multiple instances?**  
Yes. Each instance shares the same `~/.zero/zero.db` so they don't duplicate attempts.

**What model should I use?**  
`deepseek-r1:8b` is the sweet spot. `deepseek-r1:32b` produces better code if you have the VRAM.

**How does it earn if nobody merges the PR?**  
It doesn't — until the PR merges and the bounty platform pays out. ZERO submits; humans merge; money arrives. That's the pipeline.

---

## Contributing

PRs welcome. The goal is to keep it under 500 lines total.

Things that would help:
- More bounty sources (IssueHunt, Gitcoin, Bountysource)
- Better solvability scoring
- PR feedback loop (read review comments, improve fix)
- Multi-language support testing

---

## License

MIT — do whatever you want with it.

---

*Built by [@cyberranger93](https://github.com/cyberranger93)*
