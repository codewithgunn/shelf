#!/usr/bin/env python3
"""shelf: publish files to your public GitHub Pages site."""
import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB_PAGES = {".html", ".htm"}
TEXT = {".md", ".txt"}
AS_IS = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
SECRETS = {
    "an Anthropic key": r"sk-ant-[\w-]{10,}",
    "a GitHub token": r"gh[pousr]_\w{20,}|github_pat_\w{20,}",
    "an AWS key": r"AKIA[A-Z0-9]{16}",
    "a private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
}
STYLE = """
:root{color-scheme:light dark;--bg:#f7f8f6;--ink:#1d2a26;--soft:#5b6b65;--line:#d5dcd8;--link:#0b6b53}
@media(prefers-color-scheme:dark){:root{--bg:#121a17;--ink:#e6eeea;--soft:#9aaba4;--line:#2b3833;--link:#6fd3b3}}
*{box-sizing:border-box}
body{margin:0 auto;max-width:44rem;padding:3rem 1.25rem;background:var(--bg);color:var(--ink);font:1.05rem/1.6 system-ui,sans-serif}
h1{font-size:2rem;line-height:1.2;margin:0 0 .5rem}
p{color:var(--soft);margin:0 0 2rem}
a{color:var(--link)}
ul{list-style:none;margin:0;padding:0}
li{display:flex;gap:1rem;justify-content:space-between;align-items:baseline;padding:.9rem 0;border-top:1px solid var(--line)}
li a{font-weight:600;overflow-wrap:anywhere}
time{color:var(--soft);font-size:.9rem;white-space:nowrap}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}
"""


def page(title, body):
    return (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{STYLE}</style></head>"
            f"<body>{body}</body></html>\n")


def slugify(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60].strip("-")


def guess_title(file):
    if file.suffix.lower() in WEB_PAGES:
        found = re.search(r"<title[^>]*>(.*?)</title>", file.read_text(errors="replace"), re.S | re.I)
        if found and found[1].strip():
            return html.unescape(" ".join(found[1].split()))
    return file.stem.replace("-", " ").replace("_", " ").strip().capitalize()


def find_private(file, email=""):
    """Name anything in the file that should not go on a public site."""
    text = file.read_bytes().decode("utf-8", errors="ignore")
    found = [name for name, pattern in SECRETS.items() if re.search(pattern, text)]
    if email and email.lower() in text.lower():
        found.append("your email address")
    return found


def load(root):
    """Return every item, newest first."""
    items = []
    for meta in (root / "items").glob("*/meta.json"):
        items.append({**json.loads(meta.read_text()), "slug": meta.parent.name})
    return sorted(items, key=lambda i: (i["added"], i["slug"]), reverse=True)


def save(root, file, title):
    """Copy a file onto the shelf. The same title replaces the old version."""
    folder = root / "items" / slugify(title)
    added = date.today().isoformat()
    if folder.exists():
        added = json.loads((folder / "meta.json").read_text())["added"]
        shutil.rmtree(folder)  # older versions stay in git history
    folder.mkdir(parents=True)
    name = "content" + file.suffix.lower()
    shutil.copyfile(file, folder / name)
    meta = {"title": title, "added": added, "file": name}
    (folder / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    return folder


def build(root, out):
    """Turn items/ into a website in out/."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    rows = []
    for item in load(root):
        source = root / "items" / item["slug"] / item["file"]
        target = out / item["slug"]
        target.mkdir()
        link = f"{item['slug']}/"
        if source.suffix in WEB_PAGES:
            shutil.copyfile(source, target / "index.html")
        elif source.suffix in TEXT:
            body = (f'<p><a href="../">All items</a></p><h1>{html.escape(item["title"])}</h1>'
                    f"<pre>{html.escape(source.read_text(errors='replace'))}</pre>")
            (target / "index.html").write_text(page(item["title"], body))
        else:
            shutil.copyfile(source, target / source.name)
            link += source.name
        rows.append(f'<li><a href="{link}">{html.escape(item["title"])}</a>'
                    f'<time>{item["added"]}</time></li>')
    listing = f"<ul>{''.join(rows)}</ul>" if rows else "<p>Nothing here yet.</p>"
    (out / "index.html").write_text(
        page("Shelf", f"<h1>Shelf</h1><p>Things I made and wanted to keep.</p>{listing}"))
    return len(rows)


def git(*args):
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"shelf: git {args[0]} failed: {(result.stderr or result.stdout).strip()}")
    return result.stdout.strip()


def add(file, title, yes):
    if not file.is_file():
        sys.exit(f"shelf: no such file: {file}")
    if file.suffix.lower() not in WEB_PAGES | TEXT | AS_IS:
        sys.exit(f"shelf: cannot publish {file.suffix or 'this kind of'} files")
    title = title or guess_title(file)
    if not slugify(title):
        sys.exit("shelf: give it a --title with letters or numbers")
    if private := find_private(file, git("config", "user.email")):
        sys.exit(f"shelf: not published. The file contains {', '.join(private)}.")
    if not git("remote"):
        sys.exit("shelf: this project is not on GitHub yet")
    print(f'"{title}" will be public: anyone can see it.')
    if not yes and input("Publish? [y/N] ").strip().lower() != "y":
        sys.exit("shelf: cancelled")
    folder = save(ROOT, file, title)
    path = str(folder.relative_to(ROOT))
    git("add", "-A", "--", path)
    if not git("status", "--porcelain", "--", path):
        sys.exit("shelf: nothing changed since last time")
    git("commit", "-m", f"Publish {title}", "--", path)
    git("push")
    print(f"Sent. Live in a minute or two, under /{folder.name}/")


def main():
    parser = argparse.ArgumentParser(prog="shelf", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("add", help="publish a file, or update one with the same title")
    p.add_argument("file", type=Path)
    p.add_argument("--title")
    p.add_argument("--yes", action="store_true", help="skip the confirmation")
    sub.add_parser("list", help="show what is on the shelf")
    sub.add_parser("build", help="build the site into _site/")
    args = parser.parse_args()
    if args.command == "add":
        add(args.file, args.title, args.yes)
    elif args.command == "list":
        for item in load(ROOT):
            print(f"{item['added']}  {item['slug']}")
    else:
        print(f"Built {build(ROOT, ROOT / '_site')} item(s) into _site/")


if __name__ == "__main__":
    main()
