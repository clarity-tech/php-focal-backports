#!/usr/bin/env bash
# Offline checks of the version helpers in lib.sh, of scripts/sury_watch.py (its issue handling runs
# against a stand-in for `gh`), of the packages.sury.org key, and that host/install.sh's fix floors
# match branches/*.env. No network, no Docker, a few seconds.
#   bash scripts/selftest.sh
. "$(dirname "$0")/lib.sh"
fail=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: got '$2', want '$3'"; fail=1; fi; }

check "upstream_of, PPA"               "$(upstream_of 8.1.34-14+ubuntu22.04.1+deb.sury.org+1)" 8.1.34-14
check "upstream_of, sury.org"          "$(upstream_of 8.1.34-20+debsuryorg22.04.1+1)" 8.1.34-20
check "upstream_of keeps the epoch"    "$(upstream_of 1:7.4.33-43+debsuryorg22.04.1+1)" 1:7.4.33-43
check "target_version_of, sury.org"    "$(TARGET_VERSION=26.04 LOCAL_TAG=clarity3; target_version_of 8.1.34-20+debsuryorg22.04.1+1)" \
      '8.1.34-20+ubuntu26.04.1~clarity3'
check "from_sury, sury.org"            "$(from_sury 8.1.34-20+debsuryorg22.04.1+1 && echo yes || echo no)" yes
check "from_sury, PPA"                 "$(from_sury 8.1.34-14+ubuntu22.04.1+deb.sury.org+1 && echo yes || echo no)" no
for f in "$ROOT"/branches/*.env; do
  b=$(basename "$f" .env)
  check "host/install.sh has $b's fix floor" \
        "$(sed -n "s/^  $b) FLOOR=\(.*\) ;;\$/\1/p" "$ROOT/host/install.sh")" "$(sed -n 's/^FIX_FLOOR=//p' "$f")"
done

python3 -I - "$ROOT" "$SURY_ARCHIVE_KEY_FPR" <<'EOF' || fail=1
import contextlib, importlib.util, io, json, os, sys
root, fpr = sys.argv[1:3]
spec = importlib.util.spec_from_file_location("w", os.path.join(root, "scripts", "sury_watch.py"))
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
bad = 0
def check(what, got, want):
    global bad
    print(("ok   " if got == want else "FAIL ") + what + ("" if got == want else f": got {got!r}, want {want!r}"))
    bad |= got != want

S = "+debsuryorg22.04.1+1"
check("a later revision is newer", w.newer("8.1.34-21" + S, "8.1.34-20" + S) > 0, True)
check("with an epoch too", w.newer("1:7.4.33-44" + S, "1:7.4.33-43" + S) > 0, True)
check("-10 is newer than -9", w.newer("8.1.34-10" + S, "8.1.34-9" + S) > 0, True)
check("a rebuild of the same revision is newer", w.newer("8.1.34-20+debsuryorg22.04.1+2", "8.1.34-20" + S) > 0, True)
check("the same build is not newer", w.newer("8.1.34-20" + S, "8.1.34-20" + S), 0)
check("sury.org -14 is the PPA's -14, not older", w.newer("8.1.34-14" + S, "8.1.34-14+ubuntu22.04.1+deb.sury.org+1"), 0)
check("108 is newer than 108~exp1", w.newer("108" + S, "108~exp1" + S) > 0, True)
check("our build sorts above sury.org's same revision", w.vercmp("8.1.34-20+ubuntu26.04.1~clarity3", "8.1.34-20+debsuryorg26.04.1+1") > 0, True)
with open(w.sury.KEYFILE, encoding="ascii") as f:
    check("keys/debsuryorg-archive-key.asc fingerprint", w.sury.primary_fingerprint(w.sury.dearmor(f.read())), fpr)

cfg, pins = w.read_pins(root)
branches = sorted(f[:-4] for f in os.listdir(os.path.join(root, "branches")) if f.endswith(".env"))
check("a pin for every branch, and php-defaults", [n for n, _ in pins], ["php" + b for b in branches] + ["php-defaults"])
check("every pin is a literal version", [v for _, v in pins if not v[:1].isdigit()], [])

log = """php8.1 (8.1.34-21+debsuryorg22.04.1+1) jammy; urgency=medium

  * No-change backport to jammy.

php8.1 (8.1.34-21) unstable; urgency=medium

  * Fix CVE-2030-0002, CVE-2030-0001 and GHSA-2cjx-4p9f-p5vq

php8.1 (8.1.34-20) unstable; urgency=medium

  * Fix CVE-2029-9999
"""
text, ids = w.changelog_since(log, "8.1.34-20" + S)
check("ids named since the pin, and none from the pin's own entry", ids, ["CVE-2030-0001", "CVE-2030-0002", "GHSA-2cjx-4p9f-p5vq"])

def change(name, newest, ids=(), excerpt="* x"):
    return {"name": name, "pinned": "1", "newest": newest, "excerpt": excerpt, "ids": list(ids), "uploaded": "2030-01-01 00:00 UTC"}
plain, cve = [change("php8.1", "2")], [change("php8.1", "3", ["CVE-2030-0001"])]
title, body, sec = w.report(cfg, plain)
check("title without a CVE", (title, sec), ("No CVE named: newer sury.org builds (php8.1)", False))
check("title with one", w.report(cfg, cve)[0], "Security: newer sury.org builds name 1 CVE (php8.1)")
check("eight long changelogs still fit an issue", len(w.report(cfg, [change(f"php{i}", "2", excerpt="`@x #1`\n" * 9000) for i in range(8)])[1]) <= w.BODY_MAX, True)

# sync() against a stand-in for gh that keeps the issues in memory.
issues, calls = [], []
def fake_gh(*a, stdin=None):
    calls.append("api PATCH" if a[0] == "api" else " ".join(a[:2]))
    opt = lambda k: a[a.index(k) + 1]
    find = lambda n: next(i for i in issues if str(i["number"]) == n)
    if a[:2] == ("issue", "list"): return json.dumps(issues)
    if a[:2] == ("issue", "create"): 
        labels = [{"name": a[k + 1]} for k, x in enumerate(a) if x == "--label"]
        issues.append({"number": len(issues) + 1, "state": "OPEN", "body": stdin, "title": opt("--title"), "labels": labels})
        return f"#{len(issues)}"
    if a[0] == "api":
        new = json.loads(stdin); new["labels"] = [{"name": n} for n in new["labels"]]; find(a[3].rsplit("/", 1)[1]).update(new)
    if a[:2] == ("issue", "close"): find(a[2])["state"] = "CLOSED"
    return ""
w.gh = fake_gh
def run(changes):
    calls.clear()
    with contextlib.redirect_stdout(io.StringIO()): w.sync(cfg, changes)
    return [c for c in calls if not c.startswith(("issue list", "label create"))]
check("first report opens an issue", run(plain), ["issue create"])
check("the same builds again: nothing", run(plain), [])
check("newer builds: comment, then edit, now security", run(cve), ["issue comment", "api PATCH"])
check("still one issue, rewritten and labelled security", [(i["state"], i["title"], [x["name"] for x in i["labels"]]) for i in issues],
      [("OPEN", w.report(cfg, cve)[0], ["security", "sury-watch"])])
issues[0]["state"] = "CLOSED"
check("closed by hand: the same builds stay closed", run(cve), [])
two = [change("php8.1", "4"), change("php8.2", "4")]
check("then other builds open a new issue", run(two), ["issue create"])
check("one of them re-pinned: the other is not reported again", run(two[1:]), [])
check("pins caught up: the open issue is closed", run([]), ["issue close"])
check("nothing newer and nothing open: nothing", run([]), [])
sys.exit(bad)
EOF
exit $fail
