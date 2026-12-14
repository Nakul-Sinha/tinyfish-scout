# Test runs

Every case below was run on 2026-12-14 against live sites, with Ollama `llama3.2` (3B) on an RTX 4050 laptop GPU. Raw outputs are in `tests/runs/`.

## Web agent (`scout.py`)

| # | Input | Result | Verdict |
|---|-------|--------|---------|
| S1 | "What is the latest stable Python release version?" `--url python.org/downloads/` (no preload) | Skipped the start page and only searched; answered 3.15.3 | Pass on answer, fail on process (led to preloading the start URL) |
| S2 | Same, with the start page preloaded (several runs) | 3.16 (a pre-release) in most runs; the true answer was 3.15.3 | Fail: the 3B model confuses pre-release with stable |
| S3 | Same, with `SCOUT_MODEL=mistral` | Wrote tool calls as plain text and invented page contents | Fail: mistral does not do real tool calls in Ollama |
| S4 | "What are the titles of the top 3 stories right now?" `--url news.ycombinator.com` (3 runs) | All 3 titles matched the live page; one run listed an unrelated source | Pass |
| S6 | `--backend tinyfish` with no key | Clear local error asking for `TINYFISH_API_KEY` | Pass |
| S7 | Live TinyFish endpoint with no key | HTTP 401 `MISSING_API_KEY`, matching the docs | Pass (confirms the URL and auth header) |
| S5 | "Who created the Rust programming language?" (no URL, search first) | Graydon Hoare | Pass |

## Hackathon Radar (`radar.py`)

| # | Dimension | Input | Result | Verdict |
|---|-----------|-------|--------|---------|
| R1 | Sources | `collect()` | 78 events: 54 Devpost, 24 MLH; 46 online, 32 in person; deduped | Pass |
| R2 | Mode | `--online --limit 5` | 5 online events, running ones sorted by deadline | Pass |
| R3 | Location | `--query ontario` | 5 in-person Ontario events (Hack Canada, SheHacks+, DeltaHacks, UofTHacks, uOttaHack) | Pass |
| R4 | Interest (keyword) | `--query "beginner friendly"` | 5 events tagged Beginner Friendly | Pass |
| R5 | Time window (LLM) | `--ask "hackathons that start in January 2027"` | Returned events that end in January; one "why" named the wrong event | Fail: the LLM does not do date logic |
| R5b | Time window (flags) | `--from 2027-01-01 --to 2027-01-31` | 48 events, all overlapping January 2027 | Pass (flags added after R5 failed) |
| R6 | Profile (LLM) | `--online --ask "I am a first-year student and a beginner, which hackathons suit me?"` | 6 picks, mostly tagged Beginner Friendly or Open Ended | Mostly pass |
| R7 | Interest (LLM) | `--online --query ai --ask "voice or agent focused AI hackathons"` | Ranked by prize and missed Twilio Voice AI | Fail |
| R7b | Interest (keyword) | `--online --query voice` | Twilio Voice AI Hackathon | Pass |
| R8 | Cash prize (LLM) | `--online --ask "AI or machine learning hackathons with a cash prize"` | 8 picks, all with cash prizes, not all AI | Partial |
| R9 | Output | `--json --limit 1` | Valid JSON with name, dates, mode, prize, themes, url | Pass |

**Takeaway:** hard constraints (dates, mode, location, keywords) belong in the deterministic filters. The 3B model is useful for soft ranking ("suits a beginner") but not for constraints. A 7B+ tool-calling model should do better on R5, R7 and S2. That has not been tested here.

Not tested: a live TinyFish run (waiting on the organiser key), a user profile or resume as input (there is no such flag), resource requirements such as hardware or team size (the sources do not expose them), and sources beyond Devpost and MLH.
