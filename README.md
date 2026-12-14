# tinyfish-scout

A tiny web agent. Give it a goal (and optionally a starting URL). It searches, opens pages, follows links, and returns a JSON answer with sources.

Built for TinyFish. `scout.py` has two backends:

- `--backend tinyfish` sends the goal and start URL to the TinyFish Web Agent API (`/v1/automation/run-sse`), streams its progress and returns the `COMPLETE` result. It needs `TINYFISH_API_KEY`. The key comes from the organisers, so this path has not had a live run yet. The endpoint and the missing-key error were checked against the live API.
- `--backend local` (default) does the same job with a LangGraph loop and a local Ollama model. All runs in `TESTS.md` and the demo video use this backend.

## How it works

```
START -> agent --(tool calls)--> tools --> agent ... --(done)--> report -> END
```

- **agent**: `llama3.2` through Ollama with tool calling. It decides what to search or open next.
- **tools**: `web_search` (DuckDuckGo) and `open_page` (fetches a page, returns its visible text and links).
- **report**: a final call in Ollama's JSON mode. It answers only from what the agent actually read, so the output is always `{"answer": ..., "sources": [...]}`.

If you pass a start URL, it is read up front, because small models often skip that first hop.

## Run

Needs [Ollama](https://ollama.com) running with `llama3.2` pulled (`ollama pull llama3.2`).

```bash
uv venv .venv -p 3.12
uv pip install -p .venv -r requirements.txt
.venv/Scripts/python scout.py "What are the titles of the top 3 stories right now?" --url https://news.ycombinator.com
```

```json
{
  "answer": [
    "I'm leaving Canonical and planning to support open source software in Namibia",
    "Linux for M4 Macs with Vulkan 1.4; M5 Launch Imminent; Gravity Linux Release",
    "Cryptography for normies - A brief primer on keys, tactics, and threats"
  ],
  "sources": ["https://news.ycombinator.com/item?id=50882876", "..."]
}
```

To use a different model, set `SCOUT_MODEL` (for example `SCOUT_MODEL=qwen2.5:7b`). Use `--steps` to cap the agent loop.

`demo.ipynb` shows the graph and two runs. To use it, register the venv as a kernel:

```bash
uv pip install -p .venv ipykernel
.venv/Scripts/python -m ipykernel install --user --name tinyfish-scout
```

## Hackathon Radar

`radar.py` pulls open and upcoming hackathons from Devpost (its public JSON API) and MLH (schema.org event markup on the season page), dedupes them, and sorts them: running events by deadline, upcoming ones by start date.

```bash
.venv/Scripts/python radar.py                      # everything
.venv/Scripts/python radar.py --online --query ai   # plain keyword filter
.venv/Scripts/python radar.py --from 2027-01-01 --to 2027-01-31   # time window
.venv/Scripts/python radar.py --online --ask "AI or machine learning hackathons with a cash prize"
.venv/Scripts/python radar.py --json               # machine-readable
```

`--ask` hands the list to the local model, which picks the events that fit and says why. The 3B model reads requests loosely (asked for AI hackathons with cash prizes, it returns cash-prize events but not always AI ones), so put hard constraints (dates, mode, location, keywords) in the flags and use `--ask` for soft ranking. See [TESTS.md](TESTS.md) for every case that was run and how it went.

```
ends 01-25  Twilio Voice AI Hackathon                   online                    devpost  [$30,000]
            why: Twilio Voice AI Hackathon offers a $30,000 cash prize
            https://twilio.devpost.com/
```

## Web app

`web/` is a small site for the radar, deployed on Vercel at https://hackathon-radar-iota.vercel.app

- `web/api/hackathons.py` is a Vercel Python function that runs the radar collectors and returns JSON, cached at the edge for 30 minutes.
- `web/index.html` searches, filters (mode, status, source, date window) and sorts that list in the browser.
- `web/api/_radar.py` is a copy of `radar.py` so the function deploys on its own. Refresh it with `cp radar.py web/api/_radar.py`.
- Run it locally with `.venv/Scripts/python web/dev_server.py` and open http://localhost:8787.

The `--ask` LLM picks are CLI only, since they need a local Ollama model.

## Demo video

`video/demo.mp4` is a proof-of-concept video showing the TinyFish architecture and backend code plus real prototype runs. It is rendered by `video/make_video.py` from real captured runs in `video/captures/`. Every terminal scene shows the exact command and the output it printed.

## Limits

A 3B model is fast but not very smart. On pages that put pre-releases next to stable releases (python.org/downloads), it sometimes picks the pre-release. A 7B+ model with good tool calling (qwen2.5, llama3.1:8b) is more reliable. `mistral` is not a good fit: it writes its tool calls as plain text instead of making real ones.
