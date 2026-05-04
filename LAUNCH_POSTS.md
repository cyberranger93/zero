# ZERO Launch Posts — DO NOT SEND until PR #377 merges + payment confirmed

---

## LinkedIn Post (fire when $100 hits wallet/Algora)

---

I gave an AI $0 and told it to make money.

No API keys. No cloud credits. No subscription. Just a laptop and an internet connection.

Here's what happened:

→ Day 1: It found an open $100 bounty on GitHub
→ Day 1: It read the codebase, wrote the fix, submitted a PR — autonomously
→ [DATE]: PR merged. $100 received. Zero human involvement.

The entire system is 370 lines of Python.

It runs a tight loop:
1. Search GitHub + Algora for open bounties
2. Score each issue for solvability (local LLM, no API cost)
3. Fork the repo, read relevant files, generate the fix
4. Submit the PR
5. Update its own earnings log

No orchestrators. No "agents planning agents." Just a while loop that earns.

I called it ZERO because that's how much capital it needs to start.

Full source + live earnings log: github.com/cyberranger93/zero

---

If you're building in the AI agent space, I'd love to connect.
The next step is making it self-fund — once it earns $50, it starts hunting bigger bounties.

#AI #OpenSource #Agents #BuildInPublic

---

## Hacker News — Show HN (fire same day as LinkedIn)

Title: Show HN: ZERO – autonomous bounty hunter, $0 starting capital, 370 lines of Python

Body:
I built an agent that finds GitHub bounties, writes the fix, and submits PRs — with zero upfront cost.

It runs entirely locally: Ollama for inference (deepseek-r1:8b), gh CLI for GitHub ops, standard Python. No API keys, no cloud credits, no subscriptions.

The pipeline:
- Search GitHub issues labeled "bounty" + Algora.io API
- LLM scores solvability (skips vague/complex/niche issues)
- Forks repo, reads relevant files, generates minimal fix
- Submits PR, updates EARNINGS.md

Day 1 result: $100 bounty PR submitted to moorcheh-ai/memanto (awaiting merge).

Source: github.com/cyberranger93/zero
Earnings log: github.com/cyberranger93/zero/blob/master/EARNINGS.md

Happy to answer questions about the scoring heuristics or the solver pipeline.

---

## Twitter/X Thread (optional, fire same day)

Tweet 1:
I gave an AI $0.
It made $100 on day 1.
Here's how 🧵

Tweet 2:
It hunts GitHub bounties autonomously.
No API keys. No cloud. Just Ollama + gh CLI.
370 lines of Python.

Tweet 3:
The loop:
→ Search GitHub + Algora for open $25+ bounties
→ LLM scores solvability (skips hard ones)
→ Fork → read codebase → generate fix → PR
→ Update EARNINGS.md

Repeat every 5 min.

Tweet 4:
Day 1: Found a $100 bounty on moorcheh-ai/memanto
Wrote the CrewAI integration fix
Submitted PR #377
All autonomous. Zero human involvement.

Tweet 5:
Full source (370 lines): github.com/cyberranger93/zero

If this gets to $1,000 earned I'm building the hosted version.
Follow for updates. 🔁

---

## HOLD UNTIL:
- [ ] PR #377 state = "MERGED"
- [ ] Payment confirmed (Algora/BountyHub notification)
- [ ] Screenshot of payment receipt saved to /receipts/
- [ ] EARNINGS.md updated to status = "paid"
- [ ] zero.py tested end-to-end on at least one more bounty attempt
