#!/usr/bin/env python3
"""Collect human review comments made since a date on every author's ArduPilot PRs.

usage: collect_since.py YYYY-MM-DD
       (writes data/comments_since_own.jsonl, for AUTHOR's PRs, and
        data/comments_since_others.jsonl, in collect_reviews.py's record format
        plus the PR's author; chunk_comments.py --set reads them)

About a minute for a few weeks: the repository-wide comment endpoints take a
date, and reviews come 40 PRs to a GraphQL query. Comments a PR's own author
made are dropped, and so are bots.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

REPO = "ArduPilot/ardupilot"
AUTHOR = "andyp1per"
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
MAX_REVIEWS = 100


def gh(args):
    for attempt in range(5):
        p = subprocess.run(["gh", "api"] + args, capture_output=True, text=True)
        if p.returncode == 0:
            return p.stdout
        time.sleep(60 if "rate limit" in p.stderr.lower() else 3)
    sys.exit("failed: %s\n%s" % (args[:4], p.stderr))


def pages(pool, path):
    out, n = [], 1
    while True:
        got = list(pool.map(lambda i: json.loads(gh(["%s&per_page=100&page=%d" % (path, i)])), range(n, n + 6)))
        for g in got:
            out += g
        if any(len(g) < 100 for g in got):
            return out
        n += 6


def search(window):
    q = "repo:%s is:pr updated:%s..%s" % ((REPO,) + window)
    out, page = [], 1
    while True:
        d = json.loads(gh(["-X", "GET", "search/issues", "-f", "q=" + q, "-f", "per_page=100", "-f", "page=%d" % page]))
        if d["total_count"] > 1000:
            sys.exit("%s..%s has over 1000 PRs, which search cannot list: use shorter windows" % window)
        out += d["items"]
        if len(d["items"]) < 100:
            return out
        page += 1


def reviews(nums):
    owner, name = REPO.split("/")
    parts = ["p%d: pullRequest(number: %d) {number reviews(last: %d) {totalCount nodes"
             "{body url submittedAt author {login}}}}" % (n, n, MAX_REVIEWS) for n in nums]
    q = 'query {repository(owner: "%s", name: "%s") {%s}}' % (owner, name, " ".join(parts))
    return list(json.loads(gh(["graphql", "-f", "query=" + q]))["data"]["repository"].values())


def is_ai(body):
    # the markers collect_reviews.py uses
    return ("AI-generated" in body or "apreview:" in body
            or bool(re.search(r"^\s*\**\s*Verdict\s*:", body, re.M))
            or bool(re.search(r"\b(Re-)?reviewed at head\b", body, re.I)))


def is_bot(user):
    u = user.lower()
    return not u or u in ("ap-review", "copilot") or u.startswith("copilot-") or u.endswith("bot") or u.endswith("[bot]")


if len(sys.argv) != 2:
    sys.exit(__doc__)
since = sys.argv[1]
start = datetime.date.fromisoformat(since)
today = datetime.date.today()
windows = []
while start <= today:
    end = start + datetime.timedelta(days=9)
    windows.append((start.isoformat(), end.isoformat()))
    start = end + datetime.timedelta(days=1)

with ThreadPoolExecutor(6) as pool:
    prs = {p["number"]: p for w in pool.map(search, windows) for p in w}
    raw = []
    for kind, what in (("issue", "issues"), ("inline", "pulls")):
        for c in pages(pool, "repos/%s/%s/comments?since=%sT00:00:00Z" % (REPO, what, since)):
            num = int((c.get("issue_url") or c.get("pull_request_url")).split("/")[-1])
            raw.append((num, kind, (c.get("user") or {}).get("login", ""), c["created_at"], c["html_url"],
                        c.get("path") or "", c.get("body") or ""))
    nums = sorted(prs)
    for group in pool.map(reviews, [nums[i:i + 40] for i in range(0, len(nums), 40)]):
        for p in group:
            nodes = p["reviews"]["nodes"]
            if p["reviews"]["totalCount"] > MAX_REVIEWS and (nodes[0]["submittedAt"] or "")[:10] >= since:
                sys.stderr.write("#%d: only its last %d reviews were read\n" % (p["number"], MAX_REVIEWS))
            for r in nodes:
                raw.append((p["number"], "review", (r["author"] or {}).get("login", ""), r["submittedAt"] or "",
                            r["url"], "", r["body"]))

out = {"own": [], "others": []}
for num, kind, user, created, url, path, body in raw:
    # comments on issues come back from the same endpoint, and have no PR here
    if num not in prs or created[:10] < since or not body.strip() or is_bot(user):
        continue
    author = (prs[num]["user"] or {}).get("login", "")
    if user == author:
        continue
    out["own" if author == AUTHOR else "others"].append(
        {"pr": num, "title": prs[num]["title"], "state": prs[num]["state"], "author": author, "user": user,
         "kind": kind, "ai": is_ai(body), "path": path, "body": body.strip(), "url": url, "created": created})
for name, recs in out.items():
    with open("%s/comments_since_%s.jsonl" % (D, name), "w") as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")
    print("%s: %d comments on %d PRs" % (name, len(recs), len({r["pr"] for r in recs})))
