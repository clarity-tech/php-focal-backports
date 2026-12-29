#!/usr/bin/env python3
# Compare every pin (branches/*.env, and php-defaults in config.env) with the newest build on
# packages.sury.org, and report newer builds in one GitHub issue. .github/workflows/watch.yml runs
# it daily; see README "Watching packages.sury.org".
#   python3 -I scripts/sury_watch.py [--root DIR]    dry run: prints the issue it would open
#   python3 -I scripts/sury_watch.py --apply         opens, updates or closes the issue, with `gh`
#                                                    (GH_TOKEN and GH_REPO; WATCH_ASSIGNEE optional)
#
# It only reads sury.org's signed indexes and changelogs (scripts/sury.py verifies them) and never
# changes a pin, builds or releases anything: a newer build may change behaviour, so a person decides.
#
# One issue at a time, labelled LABEL. A hidden marker in its body lists the builds it reported:
#   - every newer build is in some issue already, open or closed: nothing. Closing an issue means
#     "seen, not needed", and those builds are not reported again;
#   - some build is not: the open issue is commented on (edits alone notify nobody) and rewritten,
#     or a new one is opened;
#   - no newer build: any open issue is closed.
#
# Exit 0: nothing newer, or reported. Exit 1: the watch itself cannot be trusted (sury.org
# unreachable, its index unverifiable or stale, a source missing, the source series lagging).
import argparse
import functools
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# scripts/sury.py, loaded by path: `python3 -I` does not put this directory on sys.path.
_spec = importlib.util.spec_from_file_location("sury", os.path.join(ROOT, "scripts", "sury.py"))
sury = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sury)

LABEL = "sury-watch"
SECURITY_LABEL = "security"
TRIAL = {"php8.5"}          # built by CI, never released
# Also checked, so the watch cannot go quiet if sury stops uploading to SOURCE_SERIES: a revision
# that has been in one of these for LAG_DAYS but not in SOURCE_SERIES fails the run.
CROSS_SERIES = ("noble", "resolute")
LAG_DAYS = 2
# The run fails when SOURCE_SERIES' signed index is older than this: ppa:ondrej/php froze on
# 2026-11-20, and a watch that only compares versions stays green and silent when that happens. The
# index is re-signed when any of its ~150 sources changes, usually several times a week, but it stood
# still from 2026-12-19 to 2026-12-27, so a week without a new one is not a fault.
STALE_DAYS = 14
# GitHub refuses an issue body over 65536 characters.
BODY_MAX = 60000
EXCERPTS_MAX = 48000


class Fail(Exception):
    pass


def say(msg=""):
    print(msg, flush=True)


# --- Debian version comparison, as dpkg's verrevcmp (lib/dpkg/version.c) ---
def _order(c):
    if c.isdigit():
        return 0
    if c.isalpha():
        return ord(c)
    if c == "~":
        return -1
    return ord(c) + 256


def _verrevcmp(a, b):
    i = j = 0
    while i < len(a) or j < len(b):
        first_diff = 0
        while (i < len(a) and not a[i].isdigit()) or (j < len(b) and not b[j].isdigit()):
            ac = _order(a[i]) if i < len(a) else 0
            bc = _order(b[j]) if j < len(b) else 0
            if ac != bc:
                return ac - bc
            i += 1
            j += 1
        while i < len(a) and a[i] == "0":
            i += 1
        while j < len(b) and b[j] == "0":
            j += 1
        while i < len(a) and j < len(b) and a[i].isdigit() and b[j].isdigit():
            if not first_diff:
                first_diff = ord(a[i]) - ord(b[j])
            i += 1
            j += 1
        if i < len(a) and a[i].isdigit():
            return 1
        if j < len(b) and b[j].isdigit():
            return -1
        if first_diff:
            return first_diff
    return 0


def vercmp(a, b):
    """<0, 0 or >0, as `dpkg --compare-versions a lt|eq|gt b`."""
    def split(v):
        epoch, _, rest = v.partition(":") if ":" in v else ("0", "", v)
        upstream, _, rev = rest.rpartition("-") if "-" in rest else (rest, "", "")
        return int(epoch), upstream, rev

    ea, ua, ra = split(a)
    eb, ub, rb = split(b)
    return (ea - eb) or _verrevcmp(ua, ub) or _verrevcmp(ra, rb)


def upstream_of(v):
    """As lib.sh's upstream_of: 8.1.34-20+debsuryorg22.04.1+1 -> 8.1.34-20, and the frozen PPA's
    8.1.34-9+ubuntu22.04.1+deb.sury.org+1 -> 8.1.34-9."""
    return v.split("+ubuntu", 1)[0].split("+debsuryorg", 1)[0]


def newer(new, pinned):
    """vercmp, except that between sury.org's format and the PPA's only the upstream revision counts:
    8.1.34-14+debsuryorg22.04.1+1 is 8.1.34-14+ubuntu22.04.1+deb.sury.org+1 rebuilt, though it sorts
    below it (`d` < `u`)."""
    c = vercmp(upstream_of(new), upstream_of(pinned))
    if c or sury.is_sury(new) != sury.is_sury(pinned):
        return c
    return vercmp(new, pinned)


# --- the pins ---
def read_env(path):
    """Top-level KEY=value and KEY="value" lines of a config file, unexpanded."""
    vals = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r'^([A-Z_]+)=("?)(.*?)\2\s*$', line)
            if m:
                vals[m.group(1)] = m.group(3)
    return vals


def read_pins(root):
    """(config.env's values, [(source, pinned version)]) for every branch, then php-defaults."""
    cfg = read_env(os.path.join(root, "config.env"))
    for k in ("SURY_URL", "SURY_ARCHIVE_KEY_FPR", "SOURCE_SERIES", "SOURCES"):
        if not cfg.get(k):
            raise Fail(f"config.env has no {k}")
    pins = []
    for path in sorted(glob.glob(os.path.join(root, "branches", "*.env"))):
        version = read_env(path).get("PHP_SOURCE_VERSION")
        if not version:
            raise Fail(f"{path} has no PHP_SOURCE_VERSION")
        pins.append(("php" + os.path.basename(path)[:-len(".env")], version))
    if not pins:
        raise Fail(f"no branches/*.env in {root}")
    # SOURCES="$PHP_SOURCE=$PHP_SOURCE_VERSION php-defaults=<version>": the first pair is the branch's.
    for pair in cfg["SOURCES"].split():
        name, _, version = pair.partition("=")
        if not name.startswith("$"):
            pins.append((name, version))
    return cfg, pins


# --- packages.sury.org ---
def newest(suite, name):
    """The newest stanza of this source in a verified suite, or None."""
    sts = suite.find(name)
    return max(sts, key=functools.cmp_to_key(lambda x, y: vercmp(x["Version"], y["Version"]))) if sts else None


HEADER = re.compile(r"^\S+ \(([^)\s]+)\) [^;]*;")
CVE = re.compile(r"CVE-\d{4}-\d{4,}")
GHSA = re.compile(r"GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}")


def changelog_since(text, pinned):
    """The changelog entries newer than `pinned`, and the CVE and GHSA ids they name."""
    keep = []
    for line in text.splitlines():
        m = HEADER.match(line)
        if m and vercmp(m.group(1), pinned) <= 0:
            break
        keep.append(line)
    text = "\n".join(keep).strip()
    ids = sorted(set(CVE.findall(text)), key=lambda c: tuple(int(x) for x in c.split("-")[1:]))
    return text, ids + sorted(set(GHSA.findall(text)))


def look(cfg, pins, now):
    """(changes, problems): each source with a newer build, and what makes this run untrustworthy."""
    series, changes, problems, suites = cfg["SOURCE_SERIES"], [], [], {}

    def suite(s):
        if s not in suites:
            suites[s] = sury.Suite(cfg["SURY_URL"], s, cfg["SURY_ARCHIVE_KEY_FPR"])
        return suites[s]

    src = suite(series)
    say(f"packages.sury.org {series}: InRelease verified, dated {src.date:%Y-%m-%d %H:%M} UTC")
    if now - src.date > timedelta(days=STALE_DAYS):
        problems.append(f"packages.sury.org {series}'s signed index is dated {src.date:%Y-%m-%d}, more than "
                        f"{STALE_DAYS} days ago. Has sury stopped publishing {series}, or moved again? Check "
                        "https://packages.sury.org/php/ and revisit SURY_URL and SOURCE_SERIES in config.env")
    for name, pinned in pins:
        st = newest(src, name)
        if st is None:
            problems.append(f"packages.sury.org {series} has no {name}. Has sury dropped it?")
            continue
        latest = st["Version"]
        c = newer(latest, pinned)
        say(f"{name}: pinned {pinned}; newest {latest}{'  <-- newer' if c > 0 else ''}")
        if c < 0:
            problems.append(f"{name}: the newest {series} build ({latest}) is older than the pin ({pinned})")
        elif c > 0:
            log = src.changelog(st)
            excerpt, ids = changelog_since(log, pinned)
            changes.append({"name": name, "pinned": pinned, "newest": latest, "excerpt": excerpt, "ids": ids,
                            "uploaded": f"{sury.uploaded(log).astimezone(timezone.utc):%Y-%m-%d %H:%M} UTC"})
        for other in (s for s in CROSS_SERIES if s != series):
            try:
                o = newest(suite(other), name)
                if not o or vercmp(upstream_of(o["Version"]), upstream_of(latest)) <= 0:
                    continue
                when = sury.uploaded(suite(other).changelog(o))
            except sury.Fail as e:
                problems.append(f"packages.sury.org {other}: {e}")
                continue
            msg = f"{name}: {other} has {upstream_of(o['Version'])} (uploaded {when:%Y-%m-%d}) and {series} does not"
            if now - when > timedelta(days=LAG_DAYS):
                problems.append(f"{msg} after {LAG_DAYS} days. Revisit SOURCE_SERIES in config.env")
            else:
                say(f"   note: {msg} yet")
    return changes, problems


# --- the issue ---
def builds_of(changes):
    return {f"{c['name']}={c['newest']}" for c in changes}


def marker(changes):
    return f"<!-- sury-watch reported: {' '.join(sorted(builds_of(changes)))} -->"


def reported_in(body):
    """The builds an issue's marker lists."""
    m = re.search(r"<!-- sury-watch reported: (.*?) -->", body or "")
    return set(m.group(1).split()) if m else set()


def fence(text):
    run = max((len(r) for r in re.findall(r"`+", text)), default=0)
    return "`" * max(3, run + 1)


def label_of(name):
    return f"{name} (trial)" if name in TRIAL else name


def report(cfg, changes):
    """(title, body, whether any changelog names a CVE or GHSA id)."""
    ids = sorted({i for c in changes for i in c["ids"]})
    cves = [i for i in ids if i.startswith("CVE-")]
    names = ", ".join(c["name"] for c in changes)
    if ids:
        what = f"{len(cves)} CVE{'s' if len(cves) != 1 else ''}" if cves else "security advisories"
        title = f"Security: newer sury.org builds name {what} ({names})"
        lead = ("**A changelog below names security fixes that the pinned builds do not have.** Check each against "
                "[php-src's advisories](https://github.com/php/php-src/security/advisories): an id can also be "
                "mentioned again for a follow-up fix.")
    else:
        title = f"No CVE named: newer sury.org builds ({names})"
        lead = ("**No changelog below names a CVE or GHSA id,** so this probably needs no release. Read them "
                "anyway: a fix can be listed without its id, and a new build can change behaviour. If nothing is "
                "needed, close this issue; it stays closed until sury publishes another build.")
    rows = "\n".join(f"| {label_of(c['name'])} | `{c['pinned']}` | `{c['newest']}` | {c['uploaded']} | "
                     f"{', '.join(c['ids']) or 'none'} |" for c in changes)
    room = EXCERPTS_MAX // len(changes)
    logs = []
    for c in changes:
        text = c["excerpt"]
        if len(text) > room:
            text = text[:room] + "\n... (cut here; the rest is in debian/changelog of the source package)"
        logs.append(f"<details><summary>{c['name']}: changelog entries newer than the pin</summary>\n\n"
                    f"{fence(text)}text\n{text}\n{fence(text)}\n\n</details>")
    body = f"""{marker(changes)}
packages.sury.org ({cfg['SOURCE_SERIES']}) has newer builds than this repository pins.

{lead}

| Source | Pinned | Newest | Uploaded | Named in the changelog since the pin |
|---|---|---|---|---|
{rows}

sury.org keeps only the newest build, so `make build` cannot fetch these pins any more. Rebuild the
pinned versions from the last release's `php-backports-sources_<tag>.tar`, or bump the pins as in the
README's "Adding the next fix".

""" + "\n\n".join(logs) + "\n\n---\nOpened by `scripts/sury_watch.py`. It changed no pin and built nothing.\n"
    if len(body) > BODY_MAX:
        raise Fail(f"the issue body is {len(body)} characters, over {BODY_MAX}")
    return title, body, bool(ids)


def gh(*args, stdin=None):
    p = subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True)
    if p.returncode:
        raise Fail(f"gh {' '.join(args[:2])}: {p.stderr.strip()[-400:]}")
    return p.stdout.strip()


def sync(cfg, changes):
    """Bring the watch's issue in line with `changes`."""
    # Only people with triage access can label, so nobody else's issue is ever taken for the watch's.
    issues = json.loads(gh("issue", "list", "--state", "all", "--label", LABEL, "--limit", "200",
                           "--json", "number,state,body,labels") or "[]")
    opened = sorted((i for i in issues if i["state"] == "OPEN"), key=lambda i: i["number"], reverse=True)
    if not changes:
        for i in opened:
            gh("issue", "close", str(i["number"]), "--comment", "Every pin is the newest build on packages.sury.org again.")
            say(f"closed #{i['number']}: nothing newer")
        return
    seen = {b: i for i in issues for b in reported_in(i["body"])}
    if builds_of(changes) <= seen.keys():
        said = sorted({(seen[b]["number"], seen[b]["state"].lower()) for b in builds_of(changes)})
        say("already reported in " + ", ".join(f"#{n} ({state})" for n, state in said))
        return
    title, body, security = report(cfg, changes)
    gh("label", "create", LABEL, "--force", "--color", "0e8a16", "--description", "Newer builds on packages.sury.org")
    gh("label", "create", SECURITY_LABEL, "--force", "--color", "b60205", "--description", "Names a CVE or GHSA id")
    if opened:
        n = str(opened[0]["number"])
        # The comment first: if the edit then fails, the next run reports again instead of never.
        gh("issue", "comment", n, "--body-file", "-", stdin="sury has published more builds; the description above is "
           f"updated.\n\n**{title}**")
        labels = {x["name"] for x in opened[0]["labels"]} - {SECURITY_LABEL} | ({SECURITY_LABEL} if security else set())
        gh("api", "--method", "PATCH", f"repos/{{owner}}/{{repo}}/issues/{n}", "--input", "-",
           stdin=json.dumps({"title": title, "body": body, "labels": sorted(labels)}))
        say(f"updated #{n}: {title}")
        return
    args = ["issue", "create", "--title", title, "--body-file", "-", "--label", LABEL]
    if security:
        args += ["--label", SECURITY_LABEL]
    if os.environ.get("WATCH_ASSIGNEE"):
        args += ["--assignee", os.environ["WATCH_ASSIGNEE"]]
    say(f"opened {gh(*args, stdin=body)}: {title}")


def main():
    ap = argparse.ArgumentParser(description="Report builds on packages.sury.org newer than this repository's pins.")
    ap.add_argument("--apply", action="store_true", help="open, update or close the GitHub issue")
    ap.add_argument("--root", default=ROOT, help="read config.env and branches/ from here")
    args = ap.parse_args()
    cfg, pins = read_pins(args.root)
    changes, problems = look(cfg, pins, datetime.now(timezone.utc))
    if args.apply:
        sync(cfg, changes)
    elif changes:
        title, body, _ = report(cfg, changes)
        say(f"\n== would report:\ntitle: {title}\n\n{body}")
    if not changes:
        say("nothing newer than the pins")
    for msg in problems:
        say("!! " + msg)
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Fail, sury.Fail) as e:
        say(f"!! {e}")
        sys.exit(1)
