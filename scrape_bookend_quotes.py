import csv
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

import requests
from bs4 import BeautifulSoup, Tag

BOOKEND_URL = "https://criminalminds.fandom.com/wiki/Bookend_Quotes"
API_URL = "https://criminalminds.fandom.com/api.php"
PAGE_TITLE = "Bookend_Quotes"

OUTPUT_CSV = "criminal_minds_bookend_quotes_S01-S10.csv"
PROBLEMS_LOG = "problems.log"

MAX_SEASON = 10

EP_HEADER_RE = re.compile(r"Season\s+(\d+)\s+Episode\s+(\d+)", re.IGNORECASE)

ATTR_RE = re.compile(
    r"""^(?P<narrator>[^:]{1,80})\s*:\s*
        (?P<author>[^“"]{1,120}?)\s+
        (?P<verb>said|wrote|once said|once wrote)\s*,?\s*
        [“"](?P<quote>.+)[”"]\s*\.?\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

@dataclass
class QuoteRow:
    episode_code: str
    episode_title: str
    narrator: str
    quote_text: str
    author: str
    source_url: str
    status: str


def episode_code(season: int, episode: int) -> str:
    return f"S{season:02d}E{episode:02d}"


def normalize_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def strip_footnotes(s: str) -> str:
    return re.sub(r"\[\d+\]", "", s)


def parse_quote_line(text: str) -> Tuple[str, str, str, str]:
    text = normalize_ws(strip_footnotes(text))

    m = ATTR_RE.match(text)
    if m:
        narrator = normalize_ws(m.group("narrator"))
        author = normalize_ws(m.group("author"))
        quote = normalize_ws(m.group("quote"))
        return narrator, quote, author, "Clean"

    if ":" in text:
        narrator, rest = text.split(":", 1)
        narrator = normalize_ws(narrator)
        rest = normalize_ws(rest)

        qm = re.search(r'[“"](.+?)[”"]', rest)
        quote = normalize_ws(qm.group(1)) if qm else rest

        am = re.search(r"^(.+?)\s+(said|wrote|once said|once wrote)\b", rest, re.IGNORECASE)
        author = normalize_ws(am.group(1)) if am else ""
        return narrator, quote, author, "Needs Review"

    return "", text, "", "Needs Review"


def is_episode_header_p(p: Tag) -> bool:
    if p.name != "p":
        return False
    b = p.find("b")
    if not b:
        return False
    return bool(EP_HEADER_RE.search(b.get_text(" ", strip=True)))


def extract_episode_info(p: Tag) -> Optional[Tuple[int, int, str, str]]:
    b = p.find("b")
    if not b:
        return None
    b_text = b.get_text(" ", strip=True)
    m = EP_HEADER_RE.search(b_text)
    if not m:
        return None

    season = int(m.group(1))
    ep = int(m.group(2))

    a = b.find("a")
    title = a.get_text(" ", strip=True) if a else b_text
    if a and a.get("href"):
        href = a["href"]
        ep_url = href if href.startswith("http") else f"https://criminalminds.fandom.com{href}"
    else:
        ep_url = BOOKEND_URL

    return season, ep, normalize_ws(title), ep_url


def main() -> None:
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})

    params = {
        "action": "parse",
        "page": PAGE_TITLE,
        "prop": "text",
        "format": "json",
        "formatversion": 2
    }

    resp = session.get(API_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    html = data.get("parse", {}).get("text")
    if not html:
        raise RuntimeError(f"Unexpected API response structure: {data.keys()}")

    soup = BeautifulSoup(html, "lxml")

    list_headline = soup.select_one('span.mw-headline#List')
    if not list_headline:
        list_headline = soup.find(id="List")
    if not list_headline:
        raise RuntimeError("Could not find List section anchor (id='List').")

    list_h2 = list_headline.find_parent("h2")
    if not list_h2:
        raise RuntimeError("Could not locate the <h2> header for the List section.")

    rows: List[QuoteRow] = []
    problems: List[str] = []

    current_season = None
    current_episode = None
    current_title = None
    current_source_url = BOOKEND_URL

    for el in list_h2.find_all_next():
        if el.name == "h2" and el != list_h2:
            break

        if el.name == "h3":
            season_text = el.get_text(" ", strip=True)
            sm = re.search(r"Season\s+(\d+)\s*:", season_text, re.IGNORECASE)
            if sm:
                current_season = int(sm.group(1))
                if current_season > MAX_SEASON:
                    break
                current_episode = None
                current_title = None
                current_source_url = BOOKEND_URL
            continue

        if isinstance(el, Tag) and el.name == "p" and is_episode_header_p(el):
            info = extract_episode_info(el)
            if not info:
                problems.append(f"Could not parse episode header: {el.get_text(' ', strip=True)}")
                continue

            season, ep, title, ep_url = info
            if season > MAX_SEASON:
                break

            current_season = season
            current_episode = ep
            current_title = title
            current_source_url = ep_url
            continue

        if isinstance(el, Tag) and el.name == "p":
            if current_season is None or current_episode is None or current_title is None:
                continue
            if current_season > MAX_SEASON:
                break

            text = el.get_text(" ", strip=True)
            text = normalize_ws(strip_footnotes(text))
            if not text:
                continue

            narrator, quote_text, author, status = parse_quote_line(text)

            key = (episode_code(current_season, current_episode), quote_text, author)
            if any((r.episode_code, r.quote_text, r.author) == key for r in rows):
                continue

            rows.append(
                QuoteRow(
                    episode_code=episode_code(current_season, current_episode),
                    episode_title=current_title,
                    narrator=narrator,
                    quote_text=quote_text,
                    author=author,
                    source_url=current_source_url,
                    status=status,
                )
            )

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Episode Code", "Episode Title", "Narrator", "Quote Text", "Author", "Source URL", "Status"])
        for r in rows:
            writer.writerow([r.episode_code, r.episode_title, r.narrator, r.quote_text, r.author, r.source_url, r.status])

    with open(PROBLEMS_LOG, "w", encoding="utf-8") as f:
        for line in problems:
            f.write(line + "\n")

    print(f"Wrote {len(rows)} quote rows to {OUTPUT_CSV}")
    print(f"Wrote {len(problems)} problems to {PROBLEMS_LOG}")


if __name__ == "__main__":
    main()
