"""Web Scout: a tiny web agent. Give it a goal (and optionally a starting URL),
it searches, reads pages, follows links and returns a JSON answer.

Two backends:
  tinyfish  TinyFish Web Agent API drives a real browser (needs TINYFISH_API_KEY)
  local     LangGraph loop + an Ollama model, used until the TinyFish key is available

    python scout.py "Find the latest Python release version" --url https://www.python.org
    python scout.py "..." --url https://... --backend tinyfish
"""

import argparse
import json
import os
import re
import sys
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup
from ddgs import DDGS
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

MODEL = os.getenv("SCOUT_MODEL", "llama3.2")
TINYFISH_URL = "https://agent.tinyfish.ai/v1/automation/run-sse"
PAGE_CHARS = 4000
HEADERS = {"User-Agent": "Mozilla/5.0 (WebScout; +https://github.com/Nakul-Sinha/tinyfish-scout)"}

SYSTEM = """You are Web Scout, an agent that completes goals on the web.
Tools:
- web_search(query): find relevant pages.
- open_page(url): read a page's visible text and its main links.
Work step by step: open the start URL if one is given, otherwise search first.
Follow links when the answer is on another page. Never guess facts you did not read.
When you have read enough to answer, stop calling tools and say what you found."""

REPORT = """Answer the goal using ONLY the evidence below (pages and search results the agent read).
Prefer stable or final facts over pre-release ones unless the goal asks otherwise.
If the evidence does not contain the answer, say so.
Reply with a JSON object: {"answer": "<short answer>", "sources": ["<urls the answer came from>"]}"""


@tool
def web_search(query: str) -> str:
    """Search the web. Returns the top results as title, url and snippet."""
    try:
        hits = DDGS().text(query, max_results=5)
    except Exception as e:
        return f"search failed: {e}"
    return "\n".join(f"- {h['title']} | {h['href']} | {h['body'][:160]}" for h in hits) or "no results"


@tool
def open_page(url: str) -> str:
    """Open a URL. Returns the page title, visible text (truncated) and up to 15 links."""
    try:
        r = httpx.get(url, headers=HEADERS, follow_redirects=True, timeout=15)
        r.raise_for_status()
    except Exception as e:
        return f"could not open {url}: {e}"
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "header", "footer", "nav"]):
        tag.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ")).strip()[:PAGE_CHARS]
    links = []
    for a in soup.find_all("a", href=True):
        label = a.get_text(" ", strip=True)
        if label and len(links) < 15:
            links.append(f"{label[:50]} -> {httpx.URL(str(r.url)).join(a['href'])}")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    return f"TITLE: {title}\nTEXT: {text}\nLINKS:\n" + "\n".join(links)


def build_agent(model: str = MODEL):
    """agent -> (tool calls?) -> tools -> agent ... -> report -> END"""
    tools = [web_search, open_page]
    llm = ChatOllama(model=model, temperature=0, num_ctx=8192).bind_tools(tools)
    reporter = ChatOllama(model=model, temperature=0, num_ctx=8192, format="json")

    def agent(state: MessagesState):
        return {"messages": [llm.invoke([("system", SYSTEM)] + state["messages"])]}

    def report(state: MessagesState):
        # the evidence is the task (with the start page) plus every tool result
        evidence = "\n\n".join(m.content for m in state["messages"] if m.type in ("human", "tool"))
        return {"messages": [reporter.invoke([("system", REPORT), ("user", evidence[:12000])])]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(tools))
    graph.add_node("report", report)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: "report"})
    graph.add_edge("tools", "agent")
    graph.add_edge("report", END)
    return graph.compile()


def parse_result(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.S)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return {"answer": text.strip(), "sources": []}


def run(goal: str, url: str | None = None, max_steps: int = 12, verbose: bool = True) -> dict:
    task = f"Goal: {goal}"
    if url:  # small models often skip the first hop, so read the start page for them
        if verbose:
            print(f"  -> open_page({json.dumps({'url': url})})", file=sys.stderr)
        task += f"\nStart URL: {url}\nContents of the start URL:\n{open_page.invoke(url)}"
    final = ""
    for step in build_agent().stream(
        {"messages": [("user", task)]},
        {"recursion_limit": max_steps * 2 + 1},
        stream_mode="updates",
    ):
        for node, update in step.items():
            for msg in update["messages"]:
                if node == "agent" and msg.tool_calls:
                    for call in msg.tool_calls:
                        if verbose:
                            print(f"  -> {call['name']}({json.dumps(call['args'])})", file=sys.stderr)
                elif node == "report":
                    final = msg.content
    return parse_result(final)


def run_tinyfish(goal: str, url: str | None = None, verbose: bool = True) -> dict:
    """Hand the goal to TinyFish's hosted browser agent and stream its progress."""
    key = os.getenv("TINYFISH_API_KEY")
    if not key:
        raise SystemExit("TINYFISH_API_KEY is not set. Get a key at agent.tinyfish.ai/api-keys or use --backend local.")
    # TinyFish needs a start page; without one, begin from a search results page
    url = url or f"https://duckduckgo.com/html/?q={quote_plus(goal)}"
    body = {"url": url, "goal": f"{goal}. Return JSON with keys answer and sources (list of URLs)."}
    with httpx.stream("POST", TINYFISH_URL, headers={"X-API-Key": key}, json=body, timeout=600) as r:
        if r.status_code != 200:
            r.read()
            raise SystemExit(f"TinyFish returned HTTP {r.status_code}: {r.text[:300]}")
        for line in r.iter_lines():
            if not line.startswith("data: "):
                continue
            event = json.loads(line[6:])
            kind = event.get("type")
            if verbose and kind == "STREAMING_URL":
                print(f"  live browser: {event['streaming_url']}", file=sys.stderr)
            elif verbose and kind == "PROGRESS":
                print(f"  -> {event.get('purpose', '')}", file=sys.stderr)
            elif kind == "COMPLETE":
                if event.get("status") != "COMPLETED":
                    raise SystemExit(f"TinyFish run {event.get('status')}: {event.get('error') or event.get('help_message')}")
                result = event.get("result") or {}
                return result if "answer" in result else {"answer": result, "sources": [url]}
    raise SystemExit("TinyFish stream ended without a COMPLETE event")


def main():
    p = argparse.ArgumentParser(description="Tiny local web agent")
    p.add_argument("goal")
    p.add_argument("--url", help="page to start from")
    p.add_argument("--steps", type=int, default=12, help="max agent steps (local backend)")
    p.add_argument("--backend", choices=["local", "tinyfish"], default=os.getenv("SCOUT_BACKEND", "local"))
    args = p.parse_args()
    if args.backend == "tinyfish":
        result = run_tinyfish(args.goal, args.url)
    else:
        result = run(args.goal, args.url, args.steps)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
