#!/usr/bin/env python3
# Read source packages from packages.sury.org/php, verified end to end. ppa:ondrej/php froze on
# 2026-11-20 (Launchpad label "PPA for PHP (deprecated)"); sury publishes the same signed Debian
# sources here since. Used by scripts/fetch.sh.
#   SURY_URL=... SURY_ARCHIVE_KEY_FPR=... python3 -I scripts/sury.py fetch <series> <name> <version> <dir>
#
# Chain of trust, all checked here before anything is used:
#   1. keys/debsuryorg-archive-key.asc has the v4 fingerprint SURY_ARCHIVE_KEY_FPR (config.env);
#   2. dists/<series>/InRelease verifies with gpgv against that key alone, and only the signed text
#      gpgv writes out is parsed. Its Suite or Codename must be <series>, so another suite's index
#      cannot be replayed;
#   3. Sources.gz matches the SHA256 and size in that signed text;
#   4. every file of the source package matches the SHA256 and size in its Sources stanza.
# build.sh then checks the .dsc against the upload key in keys/, exactly as for a Launchpad download:
# sury.org's .dsc files carry the same "Automated PPA Upload Key" signature.
#
# sury.org keeps only the CURRENT build of each source in a suite; the index and the pool drop the
# previous one when a new one is published. A pin resolves here only while it is current. The
# durable copy is each release's php-backports-sources_<tag>.tar (README "Keeping releases").
import base64
import email.utils
import gzip
import hashlib
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYFILE = os.path.join(ROOT, "keys", "debsuryorg-archive-key.asc")
UA = "php-focal-backports sury.py"
NOTE = ("packages.sury.org keeps only the current build: this pin stops resolving there when sury "
        "publishes the next one. Keep src/ (a release carries it as php-backports-sources_<tag>.tar).")


class Fail(Exception):
    pass


def is_sury(version):
    """True for packages.sury.org's version format (8.1.34-15+debsuryorg22.04.1+1)."""
    return "+debsuryorg" in version


def get(url, tries=3):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=300) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or n == tries - 1:
                raise Fail(f"HTTP {e.code} for {url}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if n == tries - 1:
                raise Fail(f"{url}: {e}")
        time.sleep(5 * (n + 1))


def check(data, sha256, size, what):
    if len(data) != size or hashlib.sha256(data).hexdigest() != sha256:
        raise Fail(f"{what}: got {len(data)} bytes sha256 {hashlib.sha256(data).hexdigest()}, "
                   f"the signed index says {size} bytes sha256 {sha256}")


# --- the archive key ---
def dearmor(text):
    lines = [l.strip() for l in text.strip().splitlines()]
    try:
        body = lines[lines.index("-----BEGIN PGP PUBLIC KEY BLOCK-----") + 1:
                     lines.index("-----END PGP PUBLIC KEY BLOCK-----")]
    except ValueError:
        raise Fail(f"{KEYFILE} is not an armored public key")
    if "" in body:                      # armor headers end at the first blank line
        body = body[body.index("") + 1:]
    if body and body[-1].startswith("=") and len(body[-1]) == 5:
        body = body[:-1]                # CRC24
    return base64.b64decode("".join(body))


def primary_fingerprint(key):
    """The v4 fingerprint of the first packet, which must be a public key (RFC 4880 12.2)."""
    b0 = key[0]
    if not b0 & 0x80:
        raise Fail("not an OpenPGP packet")
    if b0 & 0x40:                       # new-format header
        tag, l0 = b0 & 0x3F, key[1]
        if l0 < 192:
            ln, off = l0, 2
        elif l0 < 224:
            ln, off = ((l0 - 192) << 8) + key[2] + 192, 3
        elif l0 == 255:
            ln, off = int.from_bytes(key[2:6], "big"), 6
        else:
            raise Fail("partial-length key packet")
    else:                               # old-format header
        tag, lt = (b0 >> 2) & 0x0F, b0 & 3
        if lt == 3:
            raise Fail("indeterminate-length key packet")
        n = 1 << lt
        ln, off = int.from_bytes(key[1:1 + n], "big"), 1 + n
    body = key[off:off + ln]
    if tag != 6 or not body or body[0] != 4:
        raise Fail("the first packet is not a v4 public key")
    return hashlib.sha1(b"\x99" + len(body).to_bytes(2, "big") + body).hexdigest().upper()


def keyring(fpr):
    """keys/debsuryorg-archive-key.asc as binary key bytes for gpgv, after checking its fingerprint."""
    with open(KEYFILE, encoding="ascii") as f:
        key = dearmor(f.read())
    got = primary_fingerprint(key)
    if got != fpr.upper():
        raise Fail(f"{KEYFILE} is {got}, config.env expects SURY_ARCHIVE_KEY_FPR={fpr}")
    return key


# --- deb822 ---
def stanzas(text):
    out, cur, last = [], {}, None
    for line in text.splitlines():
        if not line.strip():
            if cur:
                out.append(cur)
            cur, last = {}, None
        elif line[0] in " \t" and last:
            cur[last] += "\n" + line.strip()
        else:
            last, _, v = line.partition(":")
            cur[last] = v.strip()
    if cur:
        out.append(cur)
    return out


class Suite:
    """One verified dists/<series> of packages.sury.org/php: its Release fields and Sources."""

    def __init__(self, base, series, fpr):
        self.base, self.series = base.rstrip("/"), series
        raw = get(f"{self.base}/dists/{series}/InRelease")
        with tempfile.TemporaryDirectory() as d:
            kr, inr = os.path.join(d, "archive.gpg"), os.path.join(d, "InRelease")
            with open(kr, "wb") as f:
                f.write(keyring(fpr))
            with open(inr, "wb") as f:
                f.write(raw)
            # The signed text on stdout (`--output -`; gpgv 2.5 leaves `--output FILE` as FILE.part),
            # status lines on stderr.
            try:
                p = subprocess.run(["gpgv", "--keyring", kr, "--status-fd", "2", "--output", "-", inr],
                                   capture_output=True)
            except FileNotFoundError:
                raise Fail("gpgv is not installed (apt-get install gpgv)")
        status = p.stderr.decode("utf-8", "replace")
        valid = [l.split() for l in status.splitlines() if l.startswith("[GNUPG:] VALIDSIG ")]
        if p.returncode != 0 or not valid or any(v[-1].upper() != fpr.upper() for v in valid):
            raise Fail(f"packages.sury.org {series} InRelease does not verify against {fpr}: {status.strip()[-400:]}")
        release = stanzas(p.stdout.decode("utf-8"))[0]
        if series not in (release.get("Suite"), release.get("Codename")):
            raise Fail(f"dists/{series}/InRelease is signed for suite {release.get('Suite')}, not {series}")
        self.date = email.utils.parsedate_to_datetime(release["Date"])
        sums = {}
        for line in release.get("SHA256", "").splitlines():
            if line.strip():
                h, size, name = line.split()
                sums[name] = (h, int(size))
        name = "main/source/Sources.gz"
        if name not in sums:
            raise Fail(f"packages.sury.org {series}: the signed Release lists no {name}")
        data = get(f"{self.base}/dists/{series}/{name}")
        check(data, *sums[name], f"{series} {name}")
        self.sources = stanzas(gzip.decompress(data).decode("utf-8"))

    def find(self, name):
        return [s for s in self.sources if s.get("Package") == name]

    def files(self, st):
        out = []
        for line in st.get("Checksums-Sha256", "").splitlines():
            if line.strip():
                h, size, fname = line.split()
                out.append((h, int(size), fname))
        if not out:
            raise Fail(f"{st.get('Package')} {st.get('Version')}: no Checksums-Sha256 in its Sources stanza")
        return out

    def url(self, st, fname):
        return f"{self.base}/{st['Directory']}/{urllib.parse.quote(fname)}"

    def changelog(self, st):
        """debian/changelog of this source, from its (verified) debian or native tarball."""
        tars = [f for f in self.files(st) if re.search(r"\.debian\.tar\.\w+$", f[2])] or \
               [f for f in self.files(st) if re.search(r"\.tar\.\w+$", f[2]) and ".orig." not in f[2]]
        if not tars:
            raise Fail(f"{st['Package']} {st['Version']}: no debian or native tarball")
        h, size, fname = tars[0]
        data = get(self.url(st, fname))
        check(data, h, size, fname)
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as t:
            names = sorted((m for m in t.getnames() if m.endswith("debian/changelog")), key=len)
            if not names:
                raise Fail(f"{fname} has no debian/changelog")
            return t.extractfile(names[0]).read().decode("utf-8", "replace")


def uploaded(changelog):
    """When the top changelog entry was signed off: sury.org publishes no per-upload date."""
    m = re.search(r"^ -- .+?>  (.+)$", changelog, re.M)
    if not m:
        raise Fail("changelog has no trailer line")
    return email.utils.parsedate_to_datetime(m.group(1))


def fetch(series, name, version, dest):
    base, fpr = os.environ.get("SURY_URL", ""), os.environ.get("SURY_ARCHIVE_KEY_FPR", "")
    if not base or not fpr:
        raise Fail("SURY_URL and SURY_ARCHIVE_KEY_FPR must be set (config.env)")
    suite = Suite(base, series, fpr)
    sts = suite.find(name)
    st = next((s for s in sts if s.get("Version") == version), None)
    if st is None:
        have = ", ".join(s["Version"] for s in sts) or f"no {name} at all"
        raise Fail(f"{name} {version} is not in packages.sury.org {series} (it has {have}). It keeps only the "
                   "current build: take older sources from a release's php-backports-sources_<tag>.tar")
    print(f"== {name} {version} (packages.sury.org {series}, InRelease verified, dated "
          f"{suite.date:%Y-%m-%d %H:%M %Z})", flush=True)
    os.makedirs(dest, exist_ok=True)
    for h, size, fname in suite.files(st):
        path = os.path.join(dest, fname)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                check(f.read(), h, size, f"{path} (already present)")
            print(f"   have {fname} (sha256 matches)", flush=True)
            continue
        data = get(suite.url(st, fname))
        check(data, h, size, fname)
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
        print(f"   got  {fname} ({size} bytes, sha256 matches the signed index)", flush=True)
    print(f"   note: {NOTE}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 6 or sys.argv[1] != "fetch":
        sys.exit("usage: sury.py fetch <series> <name> <version> <dest-dir>")
    try:
        fetch(*sys.argv[2:])
    except Fail as e:
        print(f"!! {e}", file=sys.stderr)
        sys.exit(1)
