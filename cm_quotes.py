import argparse
import csv
import random
import re
import datetime
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


DEFAULT_CSV = "data/criminal_minds_bookend_quotes_S01-S10.csv"


@dataclass
class Quote:
    episode_code: str
    episode_title: str
    narrator: str
    quote_text: str
    author: str
    source_url: str
    status: str

    @property
    def season(self) -> Optional[int]:
        m = re.match(r"S(\d{2})E(\d{2})", self.episode_code.strip(), re.IGNORECASE)
        return int(m.group(1)) if m else None

    @property
    def episode(self) -> Optional[int]:
        m = re.match(r"S(\d{2})E(\d{2})", self.episode_code.strip(), re.IGNORECASE)
        return int(m.group(2)) if m else None


def load_quotes(csv_path: Path) -> List[Quote]:
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    quotes: List[Quote] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            quotes.append(
                Quote(
                    episode_code=(row.get("Episode Code") or "").strip(),
                    episode_title=(row.get("Episode Title") or "").strip(),
                    narrator=(row.get("Narrator") or "").strip(),
                    quote_text=(row.get("Quote Text") or "").strip(),
                    author=(row.get("Author") or "").strip(),
                    source_url=(row.get("Source URL") or "").strip(),
                    status=(row.get("Status") or "").strip(),
                )
            )
    return quotes


def format_quote(q: Quote) -> str:
    header = f"{q.episode_code}  •  {q.episode_title}".strip()
    narrator = f"Narrator: {q.narrator}" if q.narrator else "Narrator: (unknown)"
    author = f"Author: {q.author}" if q.author else "Author: (unknown)"

    quote_text = q.quote_text.strip()
    if quote_text and not (quote_text.startswith("“") or quote_text.startswith('"')):
        quote_text = f"“{quote_text}”"

    return "\n".join(
        [
            header,
            "-" * max(18, len(header)),
            narrator,
            author,
            "",
            quote_text,
            "",
            f"Source: {q.source_url}" if q.source_url else "",
        ]
    ).strip()


def filter_quotes(
    quotes: List[Quote],
    season: Optional[int] = None,
    episode: Optional[int] = None,
    include_needs_review: bool = True,
) -> List[Quote]:
    result = quotes

    if not include_needs_review:
        result = [q for q in result if q.status.lower() == "clean"]

    if season is not None:
        result = [q for q in result if q.season == season]

    if episode is not None:
        result = [q for q in result if q.episode == episode]

    return result


def cmd_random(quotes: List[Quote], args: argparse.Namespace) -> int:
    filtered = filter_quotes(
        quotes,
        season=args.season,
        episode=args.episode,
        include_needs_review=not args.clean_only,
    )

    if not filtered:
        print("No quotes matched your filters.")
        return 1

    q = random.choice(filtered)
    print(format_quote(q))
    return 0


def cmd_search(quotes: List[Quote], args: argparse.Namespace) -> int:
    term = args.term.strip()
    if not term:
        print("Provide a search term.")
        return 1

    filtered = filter_quotes(quotes, include_needs_review=not args.clean_only)

    pat = re.compile(re.escape(term), re.IGNORECASE)
    matches = [
        q for q in filtered
        if pat.search(q.quote_text)
        or pat.search(q.author)
        or pat.search(q.narrator)
        or pat.search(q.episode_title)
    ]

    if args.season is not None:
        matches = [q for q in matches if q.season == args.season]

    if not matches:
        print("No matches.")
        return 0

    for i, q in enumerate(matches[:args.limit], start=1):
        snippet = re.sub(r"\s+", " ", q.quote_text)
        if len(snippet) > 120:
            snippet = snippet[:117] + "..."
        print(f"{i:>2}. {q.episode_code} • {q.episode_title} • {q.narrator or '(unknown)'} • {q.author or '(unknown)'}")
        print(f"    {snippet}")

    if len(matches) > args.limit:
        print(f"\nShowing {args.limit} of {len(matches)} matches. Increase with --limit.")
    else:
        print(f"\nFound {len(matches)} matches.")

    return 0


def cmd_stats(quotes: List[Quote], args: argparse.Namespace) -> int:
    total = len(quotes)
    clean = sum(1 for q in quotes if q.status.lower() == "clean")
    needs = total - clean

    by_season = {}
    for q in quotes:
        s = q.season or 0
        by_season[s] = by_season.get(s, 0) + 1

    print(f"Total quotes: {total}")
    print(f"Clean: {clean}")
    print(f"Needs Review/Other: {needs}")
    print("")
    print("Quotes by season:")
    for s in sorted(k for k in by_season.keys() if k != 0):
        print(f"  Season {s}: {by_season[s]}")

    return 0


def cmd_daily(quotes: List[Quote], args: argparse.Namespace) -> int:
    filtered = filter_quotes(
        quotes,
        season=args.season,
        include_needs_review=not args.clean_only,
    )

    if not filtered:
        print("No quotes matched your filters.")
        return 1

    today = datetime.date.today().isoformat()
    salt = args.salt or "cm-bookend"
    key = f"{today}|{salt}|{args.season or 'all'}"

    digest = hashlib.sha256(key.encode("utf-8")).digest()
    idx = int.from_bytes(digest[:8], "big") % len(filtered)

    q = filtered[idx]
    print(format_quote(q))
    print(f"\nDaily key: {today}" + (f" (Season {args.season})" if args.season else ""))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="cm_quotes",
        description="Criminal Minds Bookend Quotes CLI"
    )
    p.add_argument("--csv", default=DEFAULT_CSV)

    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("random")
    pr.add_argument("--season", type=int)
    pr.add_argument("--episode", type=int)
    pr.add_argument("--clean-only", action="store_true")
    pr.set_defaults(func=cmd_random)

    ps = sub.add_parser("search")
    ps.add_argument("term")
    ps.add_argument("--season", type=int)
    ps.add_argument("--limit", type=int, default=10)
    ps.add_argument("--clean-only", action="store_true")
    ps.set_defaults(func=cmd_search)

    pt = sub.add_parser("stats")
    pt.set_defaults(func=cmd_stats)

    pd = sub.add_parser("daily")
    pd.add_argument("--season", type=int)
    pd.add_argument("--clean-only", action="store_true")
    pd.add_argument("--salt")
    pd.set_defaults(func=cmd_daily)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    csv_path = Path(args.csv).expanduser().resolve()
    quotes = load_quotes(csv_path)

    random.seed()
    return args.func(quotes, args)


if __name__ == "__main__":
    raise SystemExit(main())
