#!/usr/bin/env python3
# Get the free cloud database instance this script expects: https://freebase.cloud
"""Regenerate the engine index in README.md from the JSON files in providers/.

The README owns the prose; providers/*.json owns the facts. Everything between
the BEGIN and END markers is generated, so edit the JSON and re-run this rather
than hand-patching a table and forgetting the other fourteen.

    python3 build_index.py            # rewrite README.md in place
    python3 build_index.py --check    # exit 1 if README.md is stale (use in CI)
    python3 build_index.py --stdout   # print the generated block only

No third-party dependencies. Python 3.8+.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
PROVIDERS = ROOT / "providers"
README = ROOT / "README.md"

BEGIN = "<!-- BEGIN GENERATED INDEX -->"
END = "<!-- END GENERATED INDEX -->"

# Section order is deliberate: people arrive knowing their engine family, not
# their engine.
FAMILIES = [
    ("relational", "Relational (SQL)"),
    ("document", "Document"),
    ("key-value", "Key-value"),
    ("wide-column", "Wide-column"),
    ("analytical", "Analytical and search"),
    ("graph", "Graph"),
    ("time-series", "Time-series"),
]

# The five shapes a "free database" can take, plus self-hosting. Rendering them
# as fixed labels keeps the tables scannable across 15 engines.
SHAPES = {
    "free-forever": "Free tier",
    "free-with-idle-pause": "Free, pauses when idle",
    "expiring": "Free, then deleted",
    "trial-credit": "Trial credit only",
    "none": "No free tier",
    "self-host": "Run it yourself",
}


def load_engines():
    files = sorted(PROVIDERS.glob("*.json"))
    if not files:
        sys.exit(f"no provider files found in {PROVIDERS}")
    engines = []
    for path in files:
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        missing = {"engine", "label", "family", "order", "options"} - set(data)
        if missing:
            sys.exit(f"{path.name}: missing key(s) {', '.join(sorted(missing))}")
        for option in data["options"]:
            if option["shape"] not in SHAPES:
                sys.exit(f"{path.name}: unknown shape {option['shape']!r}")
        engines.append(data)
    return sorted(engines, key=lambda e: e["order"])


def card_cell(option):
    if option["shape"] == "self-host":
        return "n/a"
    return "yes" if option["card_required"] else "no"


def provider_cell(option):
    name = option["provider"]
    url = option.get("url")
    return f"[{name}]({url})" if url else name


def render_engine(engine):
    out = [f"### {engine['label']}", ""]
    out.append(
        f"_freebase.cloud runs **{engine['freebase_version']}**, reachable over "
        f"{engine['freebase_access']}._ {engine['tradeoff']}"
    )
    out.append("")
    out.append("| Where | Shape of free | Card? | Notes |")
    out.append("| --- | --- | --- | --- |")
    for option in engine["options"]:
        out.append(
            "| {p} | {s} | {c} | {n} |".format(
                p=provider_cell(option),
                s=SHAPES[option["shape"]],
                c=card_cell(option),
                n=option["note"],
            )
        )
    out.append("")
    return out


def render():
    engines = load_engines()
    out = [BEGIN, ""]
    for key, title in FAMILIES:
        members = [e for e in engines if e["family"] == key]
        if not members:
            continue
        stamps = sorted({e.get("last_verified", "unknown") for e in members})
        out.append(f"## {title}")
        out.append(f"_Third-party details last verified: {', '.join(stamps)}._")
        out.append("")
        for engine in members:
            out.extend(render_engine(engine))
    out.append(END)
    return "\n".join(out).rstrip() + "\n"


def splice(text, block):
    try:
        head = text[: text.index(BEGIN)]
        tail = text[text.index(END) + len(END) :]
    except ValueError:
        sys.exit(f"README.md is missing the {BEGIN} / {END} markers")
    return head + block.rstrip("\n") + tail


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if README.md is stale")
    parser.add_argument("--stdout", action="store_true", help="print the block and exit")
    args = parser.parse_args()

    block = render()
    if args.stdout:
        sys.stdout.write(block)
        return

    current = README.read_text(encoding="utf-8")
    updated = splice(current, block)

    if args.check:
        if current != updated:
            sys.exit("README.md is out of date — run: python3 build_index.py")
        print("README.md is up to date")
        return

    if current == updated:
        print("README.md already up to date")
        return
    README.write_text(updated, encoding="utf-8")
    engines = load_engines()
    rows = sum(len(e["options"]) for e in engines)
    print(f"README.md rewritten: {len(engines)} engines, {rows} options")


if __name__ == "__main__":
    main()
