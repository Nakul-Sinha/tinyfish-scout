# tinyfish-scout

A tiny web agent. Give it a goal (and optionally a starting URL). It searches, opens pages, follows links, and returns a JSON answer with sources.

It started as a TinyFish project. TinyFish needs an account and credits, so this version does the same job (goal + URL in, structured answer out) with LangGraph and a local Ollama model. It needs no API keys and costs nothing to run.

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

## Limits

A 3B model is fast but not very smart. On pages that put pre-releases next to stable releases (python.org/downloads), it sometimes picks the pre-release. A 7B+ model with good tool calling (qwen2.5, llama3.1:8b) is more reliable. `mistral` is not a good fit: it writes its tool calls as plain text instead of making real ones.
