# Submission Battle Plan — deadline July 20, 2:00 PM PDT

## Checklist (Devpost requirements)

- [ ] Devpost registration + project created, track = **MemoryAgent**
- [ ] Qwen Cloud account + API key (`sk-...`)
- [ ] App runs locally end-to-end with real key
- [ ] Alibaba Cloud account + ACR image pushed
- [ ] Deployed to Function Compute (`deploy/s.yaml`) — public URL works
- [ ] GitHub repo public, MIT license visible
- [ ] Architecture diagram (mermaid in README renders on GitHub — done)
- [ ] 3-minute video recorded + uploaded to YouTube
- [ ] Devpost text description (adapt README intro)
- [ ] Optional: blog post ($500 award, 10 winners — good odds)

## Day plan

**Today (Jul 18):** accounts, API key, local end-to-end test with real
prescriptions (use synthetic/sample images — NEVER real patient data on video).
Fix extraction prompt issues found with real model.

**Tomorrow (Jul 19):** deploy to Alibaba Cloud, record video, write Devpost
description + blog post.

**Jul 20 morning:** final submission buffer. Submit by noon PDT, not 1:59.

## 3-minute video script

**0:00–0:25 — Problem.** "This is a real prescription. Millions of people —
my parents included — can't read what their doctor wrote, don't know what the
drugs do, and have no one to ask. Health illiteracy isn't an information
problem. It's a memory problem — no one tracks what you were prescribed last
March."

**0:25–1:15 — Demo, session 1.** Upload prescription photo #1 (e.g. Metformin).
Show extraction → plain-language Bangla/English explanation → medication panel
populates. Chat: "I'm allergic to penicillin." Show memory panel capturing it
(reflection step, live).

**1:15–2:10 — Demo, session 2 (the money shot).** "Four months later…" — new
browser session, upload prescription #2 containing an interacting drug. The
⚠️ warning fires: *interaction with the Metformin from your March
prescription*. Ask "what was my sugar level in my last report?" — agent answers
from episodic memory. Show the "What MediMate remembers" transparency panel.

**2:10–2:45 — Architecture.** Diagram: three memory tiers + structured med
table, reflection loop, qwen3.7-plus vision + chat, text-embedding-v4
retrieval, Function Compute + NAS persistence. "Memory here isn't a chat
transcript — it's a write policy."

**2:45–3:00 — Close.** Impact line + "built entirely on Qwen Cloud in 48
hours. Repo is open source, MIT."

## Demo data prep

Make 2-3 **synthetic** prescription images (write/print one, photograph it):
1. Rx #1: Metformin 500mg + Amlodipine 5mg (session 1)
2. Rx #2: something with a known interaction vs #1 — e.g. add Clarithromycin
   (interacts with Amlodipine) — triggers the warning demo
3. Lab report: fasting glucose slightly high — feeds the "remembered my labs" moment

## Risks

- `qwen3.7-plus` vision output format drifts → extraction prompt may need 1-2
  iterations with real key. Test FIRST thing after key arrives.
- Function Compute NAS setup friction → fallback is ECS (Option B in deploy/README.md).
- Cold-start latency in video → warm the function before recording.
