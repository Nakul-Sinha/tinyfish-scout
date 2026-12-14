"""Hackathon Radar: pulls upcoming and open hackathons from Devpost and MLH,
merges them into one list, and optionally lets the local LLM pick the ones
that fit what you ask for.

    python radar.py                                   # everything, soonest first
    python radar.py --online --query ai               # plain filters
    python radar.py --ask "beginner friendly AI hackathons I can do online"
"""

import argparse
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone

import httpx
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0 (HackathonRadar; +https://github.com/Nakul-Sinha/tinyfish-scout)"}


@dataclass
class Hackathon:
    name: str
    source: str
    start: str  # ISO date, "" when unknown
    end: str
    dates: str
    online: bool
    location: str
    url: str
    status: str = "upcoming"
    prize: str = ""
    themes: list[str] = field(default_factory=list)


def _devpost_range(dates: str) -> tuple[str, str]:
    """'Dec 19, 2026 - Jan 18, 2027' or 'Dec 19 - 21, 2026' -> ('2026-12-19', '2027-01-18')."""
    first, _, last = (part.strip() for part in dates.partition(" - "))
    year = re.search(r"\d{4}", last or first)
    if year and not re.search(r"\d{4}", first):
        first = f"{first}, {year.group(0)}"
    if re.fullmatch(r"\d{1,2}, \d{4}", last):  # 'Dec 19 - 21, 2026'
        last = f"{first.split()[0]} {last}"

    def iso(text: str) -> str:
        try:
            return datetime.strptime(text, "%b %d, %Y").date().isoformat()
        except ValueError:
            return ""

    return iso(first), iso(last)


def devpost(pages: int = 3) -> list[Hackathon]:
    found = []
    for status in ("open", "upcoming"):
        for page in range(1, pages + 1):
            r = httpx.get(
                "https://devpost.com/api/hackathons",
                params={"status[]": status, "page": page},
                headers=HEADERS,
                timeout=20,
            )
            r.raise_for_status()
            batch = r.json()["hackathons"]
            for h in batch:
                where = h["displayed_location"]["location"]
                start, end = _devpost_range(h["submission_period_dates"])
                prize = re.sub(r"<[^>]+>", "", h.get("prize_amount") or "")
                found.append(Hackathon(
                    name=h["title"],
                    source="devpost",
                    start=start,
                    end=end,
                    dates=h["submission_period_dates"],
                    online=where.lower() == "online",
                    location=where,
                    url=h["url"],
                    status=status,
                    prize="" if re.fullmatch(r"\D*0", prize) else prize,
                    themes=[t["name"] for t in h.get("themes", [])],
                ))
            if len(batch) < 9:
                break
    return found


def mlh(season: int | None = None) -> list[Hackathon]:
    season = season or (date.today().year + 1 if date.today().month >= 7 else date.today().year)
    r = httpx.get(f"https://mlh.io/seasons/{season}/events", headers=HEADERS, timeout=20, follow_redirects=True)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    today = datetime.now(timezone.utc).date().isoformat()
    found = []
    for ev in soup.find_all(attrs={"itemtype": "https://schema.org/Event"}):
        meta = {m["itemprop"]: m.get("content", "") for m in ev.find_all("meta", attrs={"itemprop": True})}
        start, end = meta.get("startDate", "")[:10], meta.get("endDate", "")[:10]
        if not start or (end or start) < today:
            continue
        place = ev.find(attrs={"itemprop": "location"})
        location = place.find(attrs={"itemprop": "name"}).get_text(strip=True) if place and place.find(attrs={"itemprop": "name"}) else ""
        name_tag = ev.find(["h3", "h4"])
        online = "Online" in meta.get("eventAttendanceMode", "")
        found.append(Hackathon(
            name=name_tag.get_text(strip=True) if name_tag else meta.get("url", ""),
            source="mlh",
            start=start,
            end=end,
            dates=f"{start} to {end}" if end else start,
            online=online,
            location="Online" if online and not location else location,
            url=meta.get("url", ""),
        ))
    return found


def collect() -> list[Hackathon]:
    events, seen = [], set()
    for source in (devpost, mlh):
        try:
            batch = source()
        except Exception as e:  # one dead source should not kill the radar
            print(f"[radar] {source.__name__} failed: {e}")
            continue
        for h in batch:
            key = re.sub(r"[^a-z0-9]", "", h.name.lower())
            if key not in seen:
                seen.add(key)
                events.append(h)
    today = date.today().isoformat()
    return sorted(events, key=lambda h: (max(h.start or "9999", today), h.end))


def matches(h: Hackathon, query: str) -> bool:
    blob = " ".join([h.name, h.location, *h.themes]).lower()
    return all(word in blob for word in query.lower().split())


def ask(events: list[Hackathon], request: str, model: str = "llama3.2") -> list[dict]:
    """Let the local model pick the events that fit a free-form request."""
    from langchain_ollama import ChatOllama

    listing = "\n".join(
        f"{i}. {h.name} | {h.dates} | {'online' if h.online else h.location} | themes: {', '.join(h.themes) or '-'} | prize: {h.prize or '-'}"
        for i, h in enumerate(events)
    )
    prompt = (
        f"Request: {request}\n\nHackathons:\n{listing}\n\n"
        'List EVERY hackathon that fits the request (up to 8), best fit first. '
        'Reply with JSON: {"picks": [{"id": <number>, "why": "<short reason>"}]}'
    )
    llm = ChatOllama(model=model, temperature=0, num_ctx=8192, format="json")
    try:
        picks = json.loads(llm.invoke(prompt).content).get("picks", [])
    except json.JSONDecodeError:
        return []
    out = []
    for p in picks:
        if isinstance(p, dict) and isinstance(p.get("id"), int) and 0 <= p["id"] < len(events):
            out.append({**asdict(events[p["id"]]), "why": p.get("why", "")})
    return out


def show(rows: list[dict]):
    for h in rows:
        where = "online" if h["online"] else h["location"]
        extra = f"  [{h['prize']}]" if h["prize"] else ""
        when = f"ends {h['end'][5:]}" if h["status"] == "open" else h["start"] or "?"
        print(f"{when:<10}  {h['name'][:42]:<42}  {where[:24]:<24}  {h['source']:<7}{extra}")
        if h.get("why"):
            print(f"{'':10}  why: {h['why']}")
        print(f"{'':10}  {h['url']}")


def main():
    p = argparse.ArgumentParser(description="Upcoming hackathons from Devpost and MLH")
    p.add_argument("--online", action="store_true", help="online events only")
    p.add_argument("--query", help="keywords that must appear in name, location or themes")
    p.add_argument("--from", dest="date_from", help="only events still running on or after this date (YYYY-MM-DD)")
    p.add_argument("--to", dest="date_to", help="only events that start on or before this date (YYYY-MM-DD)")
    p.add_argument("--ask", help="free-form request; the local LLM picks matching events")
    p.add_argument("--limit", type=int, default=25)
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args = p.parse_args()

    events = collect()
    if args.online:
        events = [h for h in events if h.online]
    if args.query:
        events = [h for h in events if matches(h, args.query)]
    if args.date_from:  # overlap test: the event has not ended before the window opens
        events = [h for h in events if (h.end or h.start) >= args.date_from]
    if args.date_to:
        events = [h for h in events if h.start and h.start <= args.date_to]
    rows = ask(events, args.ask) if args.ask else [asdict(h) for h in events]
    rows = rows[: args.limit]
    print(json.dumps(rows, indent=2, ensure_ascii=False) if args.json else "", end="")
    if not args.json:
        print(f"{len(rows)} hackathons\n")
        show(rows)


if __name__ == "__main__":
    main()
