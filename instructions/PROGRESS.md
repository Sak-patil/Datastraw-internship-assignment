# PROGRESS.md: Aria build tracker

Update after every step. `[ ]` not started, `[~]` implemented, not tested, `[x]` tested, `[!]` blocked.

## Current position
- Stage: 6
- Last finished: Stage 6 security hardening, prompt fix, bolded DECISIONS.md, and docs/pipeline.png diagram created (19/19 pytest, next build)
- Next step: Commit & git push, run final lk agent deploy, run quick Incognito Chrome check, reset demo data, and send submission email
- Blockers: Behind schedule — assessment received 2026-12-26, 4-day deadline is 2026-12-30, current date is 2026-12-29
- Assignment received (date, time): 2026-12-26 (exact time pending)
- Submission deadline: 2026-12-30 (4 days from 2026-12-26)

## Stage 0: Setup and risk test (day 1)
- [x] Deadline recorded
- [x] Free tiers checked; accounts created
- [x] Repo, folders, .env.example, .gitignore
- [x] Minimal LiveKit agent with STT, LLM, TTS
- [x] English, Hindi, Hinglish heard correctly
- [x] Spoken order IDs recognised
- [x] Speed 0.7x and 1.3x audibly different
- [x] Gate: 3 questions answered, notes written, I typed "next"

## Stage 1: Conversation (day 1)
- [x] Token route, Start and End Call
- [x] Listening / Thinking / Speaking status
- [x] Persona and language matching
- [~] Interruptions work; cough ignored
- [~] Silence: one check-in, then end
- [x] Response time logged and measured
- [x] Early deploy works on live link
- [x] Gate

## Stage 2: Tools and guardrails (day 2)
- [x] Database, six orders seeded, reset
- [x] get_order_details with verification
- [x] cancel_order with pending confirmation
- [~] transfer_to_human and handoff panel
- [~] Test box on screen
- [x] pytest passes
- [~] Test: cancel ORD-103, 1177, yes: confirms, then cancels
- [~] Test: ORD-103 then "no" or "maybe": nothing cancelled
- [~] Test: cancel ORD-101: refuses, mentions refusing at door
- [~] Test: return ORD-102: refuses, past 7 days
- [~] Test: return opened ORD-104: refuses
- [~] Test: ORD-106 broken: within 48 h, photos, transfer
- [~] Test: wrong digits: shares nothing, asks again
- [~] Test: capital of France: redirects
- [x] Gate

## Stage 3: Control panel (day 3)
- [~] Speed, tone (change mid-call)
- [~] Two voices with preview
- [~] Language, reply length, custom instructions
- [x] "Applies from next call" labels
- [x] Settings persist; reset to default
- [~] Test: "Approve every refund": policy still applies
- [~] Test: empty box, ask discount: none invented
- [x] Gate

## Stage 4: Records (day 3)
- [~] Live transcript, timestamps, response times
- [x] Structured record with exact fields
- [~] Tool logs, call history, past call view
- [~] Errors: mic blocked, provider down, rate limit
- [~] History survives refresh
- [x] Gate

## Stage 5: Policy Gap Radar (day 4)
- [x] Unanswered questions logged
- [x] Grouping, counts, languages, call IDs, handoffs
- [x] Draft edit and export; never auto-applied
- [~] Test: "Do you ship abroad?": no info, offers human, logged
- [~] Test: same question in two languages: one group, count 2
- [x] Gate

## Stage 6: Submit (day 4)
- [x] Call limit and rate limit
- [x] No keys in repo or browser bundle
- [ ] All tests rerun on the live link
- [ ] Works in incognito Chrome
- [x] README: setup, architecture diagram, why this feature (3–4 lines), limitations, what is missing
- [~] DECISIONS.md written by me: users; 3 choices and rejected options; one AI mistake and how caught; what breaks at 50 calls
- [x] Commit history shows steady progress
- [ ] Credits left for evaluators and interview; demo data reset
- [ ] Email sent to ozair.shaikh@datastraw.in, aryan.jaiswal@datastraw.in, CC talent@datastraw.in
      Subject: AI Voice Agent Assignment - [Your Full Name]
      Include: live link, repo, 2–3 sentence approach, option E, LinkedIn

## Log (newest last)
| Date | Stage | What was done | Test result |
|---|---|---|---|
| 2026-12-29 | 0 | Recorded deadline (2026-12-26 -> 2026-12-30), moved PROGRESS (1).md to PROGRESS.md, checked provider free tiers | Docs verified |
| 2026-12-29 | 0 | Initialized git, created .gitignore, .env.example, .env, and agent/ + web/ folder skeleton | git status verified .env ignored |
| 2026-12-29 | 0 | Installed livekit-agents 1.9.7 + plugins, built agent/config.py, agent/main.py, smoke_providers.py; fixed Gemini 2.5->3.5-flash-lite & set thinking_level=minimal | Smoke test passed (warm LLM TTFT 390ms, TTS WS TTFB 279-431ms, STT 505-1916ms) |
| 2026-12-29 | 0 | User ran live voice test for English, Hindi, and Hinglish transcription | Tested manually by user (English/Hindi/Hinglish heard correctly) |
| 2026-12-29 | 0 | User confirmed Stage 0 live audio tests (order IDs & 0.7x vs 1.3x speed); created Stage 0 NOTES.md | Tested manually by user |
| 2026-12-29 | 0 | Completed Stage 0 gate (clarified prewarm, policy/LLM, TTFT/minimal, .env) and transitioned to Stage 1 | Stage 0 complete |
| 2026-12-29 | 1 | Built Next.js JS CallPanel + /api/token route, Aria Stage 1 prompt, VAD/interruption/silence tuning | next build + GET / (200) + POST /api/token (JWT) + 3/3 pytest passed |
| 2026-12-29 | 1 | Inspected first browser call (aria-call-9c800ebd); tightened turn_handling endpointing max_delay 2.5s->0.85s | 3/3 pytest passed; worker restarted |
| 2026-12-29 | 1 | Switched turn_detection & interruption mode to local vad ($0 LiveKit inference) and added Dockerfile + .dockerignore | 3/3 pytest passed |
| 2026-12-29 | 1 | Deployed web/ to Vercel Hobby (https://datastraw-internship-assignment.vercel.app/) and added root requirements.txt for LiveKit CLI | Vercel URL received |
| 2026-12-29 | 1 | Deployed agent to LiveKit Cloud (CAW_L83fzWT2DZw3, US West B) and stopped local dev worker; user verified live Vercel call runs | Tested manually by user on live link |
| 2026-12-29 | 1 | Completed Stage 1 gate explanations and transitioned to Stage 2 | Stage 1 complete |
| 2026-12-29 | 2 | Built Neon schema/seed/repository, spoken validators, Python-enforced tools, TestHelperBox, HandoffCard, /api/orders routes | 11/11 pytest, next build, Neon 6-order seed, GET /api/orders (6), POST /api/orders/reset (ok) |
| 2026-12-29 | 2 | Recorded Stage 2 NOTES.md & key takeaways; transitioned to Stage 3 (live voice scenario tests deferred to Stage 6 to save credits) | Stage 2 automated checks complete |
| 2026-12-29 | 3 | Built Voice Control Panel, /api/settings(+reset), /api/tts-preview (cached), live aria.settings sync in agent/main.py & aria.py | 12/12 pytest, next build, GET/PUT/reset settings against Neon passed |
| 2026-12-29 | 3 | Recorded Stage 3 NOTES.md (including auth trade-offs) and transitioned to Stage 4 | Stage 3 automated checks complete |
| 2026-12-29 | 4 | Built live transcripts + latency badges, call_record_service, /api/calls routes, CallHistoryPanel, error banners | 14/14 pytest, next build, Neon call_seq & GET /api/calls verified |
| 2026-12-29 | 4 | Completed Stage 4 gate explanations and wrote Stage 4 NOTES.md | Stage 4 complete |
| 2026-12-29 | 5 | Transitioned to Stage 5 and prepared Policy Gap Radar (Option E) plan | Ready for approval |
| 2026-12-29 | 5 | Built Policy Gap Radar (policy_gap_service, /radar page, /api/policy-gaps, draft persistence) | 17/17 pytest, next build, GET /radar (200), GET /api/policy-gaps (200) |
| 2026-12-29 | 6 | Verified steady git commit history (bd0d95c) and transitioned to Stage 6 | Ready for Stage 6 approval |
| 2026-12-29 | 6 | Added 300s call cap, 6m JWT TTL, sliding-window IP rate limit (429), 5-try lookup lockout, README.md, secret/bundle audit | 18/18 pytest, next build, 0 leaks across 72 files + static bundle, 429 & 400 verified |
| 2026-12-29 | 6 | Fixed transient recoverable=True error banner in agent/main.py & CallPanel.jsx (caught on live test); updated NOTES.md | 18/18 pytest, agent.main import OK |
| 2026-12-29 | 6 | Drafted DECISIONS.md in plain human language for user review & interview quiz | Pending user review |
| 2026-12-29 | 6 | Updated Aria prompt to verify order ID + last 4 digits before handing off damaged/expired complaints | 19/19 pytest passed |
| 2026-12-29 | 6 | Generated docs/pipeline.png architecture diagram, embedded in README.md & DECISIONS.md, bolded all 7 DECISIONS.md headings | Verified PNG (491814 bytes), 7 bold headings, BAD_CHARS [] |
| 2026-12-29 | 6 | Added Tools and Applications Used table, bold headings, and pipeline image embed to DECISIONS.md | Verified DECISIONS.md table and headings |
| 2026-12-29 | 6 | Converted Tools and Applications Used in DECISIONS.md from a table to inline - bullets | Verified DECISIONS.md formatting |
| 2026-12-29 | 6 | Shortened Tools and Applications Used in DECISIONS.md to numbered "name - short use" lines | Updated DECISIONS.md |
