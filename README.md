# php-focal-backports

Security-patched PHP packages for **Ubuntu 20.04 (focal)**, which no supplier builds any more:
every PHP branch that Ondřej Surý's PPA fixed, which is **7.4, 8.0, 8.1, 8.2, 8.3 and 8.4**, at the
**2026-12-17 PHP security release**. Also PHP 8.1 for **Ubuntu 26.04 (resolute)**, plus 8.2 and 8.3 for 26.04 on arm64. Built and tested on arm64 (AWS Graviton) and
amd64. PHP 8.5 is built for focal as a trial only, and never released.

## Why it exists

On **2026-12-17** PHP released 8.6.1, 8.5.14, 8.4.29, 8.3.38 and 8.2.37, security releases that fix
15 CVEs in every branch (php.net rated the highest CRITICAL). Among them:
- CVE-2026-151113 and CVE-2026-150630: mod_php (`apache2handler`) use-after-free during internal
  redirects, and memory corruption after an included script is aborted; either can lead to code
  execution. PHP-FPM and CGI are not affected;
- CVE-2026-151070: `mysqli_real_escape_string()`, `PDO::quote()` and emulated prepares fail to
  escape on a `gb18030` connection, which can lead to SQL injection;
- CVE-2026-128988: `escapeshellcmd()` and `mail()`'s fifth argument fail to escape under a legacy
  multibyte `LC_CTYPE` (GBK, Big5, ...), which can lead to command injection;
- CVE-2026-150691: OPcache JIT memory corruption after a process is killed mid-compilation (JIT
  enabled only);
- CVE-2024-8928: temporary files of aborted CGI/FPM requests are left behind and can fill the disk.

sury released the upstream versions as 8.2.37-1, 8.3.38-1, 8.4.29-1 and 8.5.14-1, and backported
the 8.2.37 fixes to the end-of-life branches as 1:7.4.33-43, 1:8.0.30-37 and 8.1.34-20 (each built
for every series on packages.sury.org the same day). 8.1's changelog names all 15 CVEs. 8.0's names
14 and 7.4's 13, because the others are in code those branches do not have:
- CVE-2026-150739, an unbounded loop in `DateTimeZone::getTransitions()`. Upstream's advisory
  ([GHSA-2cjx-4p9f-p5vq](https://github.com/php/php-src/security/advisories/GHSA-2cjx-4p9f-p5vq))
  gives its range as every version below 8.2.37, but its text says the loop was added in 8.1.0, and
  neither the 7.4 nor the 8.0 source has it. (An earlier version of this README called both exposed.)
- CVE-2026-150691, the JIT, which 7.4 does not have.

The release before, on **2026-11-19**, PHP released 8.5.13, 8.4.28, 8.3.37 and 8.2.36, which fix 12 to 18 CVEs per branch.
Among them:
- CVE-2026-129289: PHP-FPM request smuggling through an unread request body;
- CVE-2026-129291: a PHP-FPM epoll use-after-free, which can lead to local privilege escalation;
- CVE-2026-129496: a timezone cache use-after-free, which can lead to remote code execution;
- CVE-2026-126714 and CVE-2026-115560: session handling bugs, which can lead to remote code
  execution;
- CVE-2026-129538: a PHP-CGI out-of-bounds read and write.

The PPA released the upstream versions as 8.2.36-1, 8.3.37-1, 8.4.28-1 and 8.5.13-1. It backported
the 8.2.36 fixes to the end-of-life branches as 1:7.4.33-36, 1:8.0.30-30 and 8.1.34-13. Each
changelog lists its CVEs. These bundles rebuild packages.sury.org's builds of 2026-12-13 (`-42`,
`-36`, `-19`, `-5`), which name no new CVE: a SOAP DTD node fix, an opcache range-inference hang fix
(GH-19679), packaging and OpenSSL 4.0 build fixes, and for 7.4 and 8.0 follow-up fixes for two
earlier backports (GHSA-m8rr-4c36-8gq4, GHSA-hrwm-9436-5mv3). They also drop the PPA's backport of
CVE-2024-11235 to 7.4, 8.0 and 8.1, which upstream's advisory says those branches never needed.

These were the PPA's last uploads. On 2026-11-20 it was relabelled "PPA for PHP (deprecated)" and
froze. sury now publishes the same signed sources at packages.sury.org, whose later builds
(`8.2.36-3`, ...) add packaging cleanup and a SOAP DTD fix, and no CVE fix. `scripts/fetch.sh`
reads both: a `+debsuryorg` pin from packages.sury.org, checked against its signed index, and any
other from Launchpad, which keeps serving the frozen PPA's files.

The release before, on 2026-10-21, fixed **CVE-2026-109618 and CVE-2026-109619** ("PHP2Shell") in
8.5.12, 8.4.27, 8.3.36 and 8.2.35. PHP 7.4, 8.0 and 8.1 are past their upstream end of life.
`ppa:ondrej/php` shipped fixed uploads of every branch, each carrying the fix. For 7.4, 8.0 and
8.1 the fix is the maintainer's backported patch, "Avoid state corruption via bailout". Either
way, the PPA's fixes covered some systems only:

- **Ubuntu 20.04 got nothing from the PPA.**
  - The PPA stopped building focal in 2025, and deleted its last focal build of every branch on
    2025-06-09. Those were 7.4.33-20, 8.0.30-13, 8.1.32-1, 8.2.28-1, 8.3.21-1 and 8.4.7-1.
  - packages.sury.org has no focal suite.
  - So a 20.04 host running the PPA's PHP had nothing to install.
  - Ubuntu's own focal php7.4 (7.4.3) is a different package line. Ubuntu fixed it through Ubuntu
    Pro (USN-8948-2); this project is not for it.
- **Ubuntu 26.04 on arm64 lagged.** On 2026-10-22, packages.sury.org's resolute arm64 index still
  served the pre-fix 8.1.34-8, while amd64 already had 8.1.34-9. By 2026-10-24 both architectures
  served 8.1.34-9, so that gap has closed. The resolute target stays: its build is the same signed
  source, with the DNS telemetry compiled out (see [No phone-home](#no-phone-home)). The same
  2026-10-24 index still served pre-fix 8.2.34, 8.3.35 and 8.5.11 on arm64, while amd64 had the
  fixed releases, so this project also builds 8.2 and 8.3 for resolute on arm64. By 2026-11-23
packages.sury.org served the 2026-11-19 builds of every branch on both architectures; these bundles
stay the same signed sources with the telemetry compiled out. 8.5 is left out:
  Ubuntu 26.04 ships its own fixed php8.5 (USN-8948-1), and these bundles do not replace Ubuntu's
  builds.

This project rebuilds the PPA's own **signed** source packages, **unchanged**, for each target. The
fix comes from upstream and the PPA's maintainer, not from us. What this adds is a way to rebuild
that source safely for a series nobody builds any more:
- it verifies the signature;
- it rebuilds against the same libraries the PPA used;
- it tests the result, including mod_php, and can check API parity with a running host;
- it installs with guards that refuse a partial or surprising upgrade.

The PPA publishes one Debian source per series with a "No-change backport" changelog entry. We take
the jammy upload, since the PPA has no focal or resolute, and add a "Rebuild of ... for Ubuntu
<version>" entry.

## Branches and targets

Two variables select a build:
- `PHP_BRANCH` selects one of `branches/*.env`, which pin the branch's fixed upload and its fix
  floor. It defaults to `8.1`.
- `TARGET` selects one of `targets/*.env`, which set the series, the libraries to rebuild first and
  the packages `scripts/test.sh` installs. It defaults to `focal`.

| `PHP_BRANCH` | Build rebuilt (packages.sury.org jammy, `+debsuryorg22.04.1+1`) | The 2026-12-17 fixes | Fix floor | Targets |
|---|---|---|---|---|
| 7.4 | 1:7.4.33-43 | sury's backport of 8.2.37 (13 of 15 CVEs; the other two do not affect 7.4) | 1:7.4.33-43 | focal |
| 8.0 | 1:8.0.30-37 | sury's backport of 8.2.37 (14 of 15 CVEs; the other does not affect 8.0) | 1:8.0.30-37 | focal |
| 8.1 | 8.1.34-20 | sury's backport of 8.2.37 | 8.1.34-20 | focal, resolute |
| 8.2 | 8.2.37-1 | upstream 8.2.37 | 8.2.37-1 | focal, resolute (arm64) |
| 8.3 | 8.3.38-1 | upstream 8.3.38 | 8.3.38-1 | focal, resolute (arm64) |
| 8.4 | 8.4.29-1 | upstream 8.4.29 | 8.4.29-1 | focal |
| 8.5 | 8.5.14-1 | upstream 8.5.14 | 8.5.14-1 | focal, **trial only** |

Every build also keeps the fixes of the 2026-11-19 release and the PHP2Shell fix of 2026-10-21
(CVE-2026-109618, CVE-2026-109619). For 7.4, 8.0 and 8.1 those are the PPA's and sury's backported
patches; for 8.2 and later, the upstream releases.

The fix floor is the first Debian version carrying the 2026-12-17 fixes. `scripts/test.sh` fails a
build below it, and `host/install.sh` refuses one. Every branch's changelog must also name five of
the 2026-12-17 CVEs (151113, 150630, 151070, 128988 and CVE-2024-8928), five of the 2026-11-19
CVEs (129289, 129291, 129496, 126714, 115560) and the PHP2Shell pair. For 8.2 and
later, the test also checks that `PHP_VERSION` reaches the upstream release.

| `TARGET` | Series | For | Tested package set |
|---|---|---|---|
| `focal` (default) | Ubuntu 20.04 | hosts that ran the PPA's PHP before it dropped focal | a typical Laravel web node's packages, and mod_php |
| `resolute` | Ubuntu 26.04 | images that install PHP 8.1, 8.2 or 8.3 from packages.sury.org | the same set, with their dependencies |

The resolute target builds 8.1 on both architectures, and 8.2 and 8.3 on arm64 only, where
packages.sury.org's builds lagged. Other branches come from packages.sury.org. Another branch would
go in `TARGET_BRANCHES` in `targets/resolute.env` and the CI matrix.

## What it builds

`config.env` and the two files it sources pin everything. Each build rebuilds two sources:

| Source | Version taken (jammy) | Built as (focal / resolute) | Why |
|---|---|---|---|
| php&lt;branch&gt; | see the table above | e.g. 8.1.34-20+ubuntu20.04.1~&lt;LOCAL_TAG&gt; / 8.1.34-20+ubuntu26.04.1~&lt;LOCAL_TAG&gt; | carries the fixes |
| php-defaults | 108+debsuryorg22.04.1+1 | 2:108+ubuntu20.04.1~&lt;LOCAL_TAG&gt; / 2:108+ubuntu26.04.1~&lt;LOCAL_TAG&gt; | provides `php-common`, which every branch needs at a version focal and resolute do not have |

php-defaults is needed on both targets:
- Every branch's current packages need `php-common` >= 2:103~ (the PPA's last uploads needed
  >= 1:81~, and 8.4 and 8.5 >= 2:95~). Focal's own is 1:75. The frozen PPA's php-defaults stops at
  101, and packages.sury.org serves only its current one: 108 since 2026-12-15. It makes PHP 8.6
  the default, which changes only the metapackages (`php`, `php-fpm`, ...), which
  `host/install.sh` never installs.
- 108 replaced 108~exp1, which `v2026.12-sury-clarity2` was built from (that release's sources tar
  keeps it). For `php-common` the only difference is `php-fpm-socket-helper`: it now removes the
  `php-fpm.sock` alternative when php-fpm stops even if the socket is already gone. Our build of
  2:108 sorts above 2:108~exp1 and above sury's own 2:108+debsuryorg build.
- Resolute's own, 2:99ubuntu1, is new enough but declares `Breaks: php8.1-common`, so the two cannot
  be installed together.

Building ours first also puts sury's `/usr/lib/php/php-common.mk` in place, which every branch's
`debian/rules` includes, so both targets' binaries are built the same way. That file is also what
switches on the version-check telemetry; see [No phone-home](#no-phone-home).

The version is always `<revision>+ubuntu<version>.1~<LOCAL_TAG>`, with no `~` straight after the
Debian revision, so it compares >= the revision it rebuilds and a fix-floor check passes. An epoch
(`1:` for 7.4 and 8.0) is kept. Bump `LOCAL_TAG` for every new build; the release workflow uses
`clarity3` (since the 2026-12-17 release; `clarity2` before).

Every bundle also carries its own build of php-defaults, and on focal of the eight libraries below,
under the same `LOCAL_TAG`. So bundles of different branches carry, for example,
`php-common 2:108~exp1+ubuntu20.04.1~clarity2` (in `v2026.12-sury-clarity2`) and `libzstd1 1.4.8+dfsg-2+ubuntu20.04.1~clarity2` with
the same version but different bytes. php-common is arch `all`, so the arm64 and amd64 bundles do too.
`host/install.sh` never installs the libraries, and installs php-common only when the host's is
too old, so hosts are unaffected. Do not load several bundles into one apt repository.

- **focal:** it sorts above the PPA's last focal build of each branch, such as
  8.3.21-1+ubuntu20.04.1+deb.sury.org+1. It sorts **below** an official PPA build of the same
  revision, so if the PPA ever publishes one for focal again, apt prefers it.
- **resolute:** it sorts above sury's 8.1.34-8+0~20260703.81+ubuntu26.04~1.gbp86d822. packages.sury.org
  uses a different format, so it also sorts **above** sury's own 8.1.34-9
  (8.1.34-9+0~20261021.82+ubuntu26.04~1.gbp4e430a), and above its newer format
  (8.1.34-19+debsuryorg26.04.1+1). At equal pin priority, apt keeps ours until sury publishes a
  later revision.

### Focal: the PPA's own libraries

The PPA did not build its focal PHP against plain focal. The build logs of its last focal uploads
of each branch are on Launchpad (arm64; each `branches/<branch>.env` links its own). They show the
PPA's own builds of eight libraries in the build environment, and some of them are compiled into
PHP. So the focal target rebuilds those libraries first, from the PPA's focal uploads. The uploads
are deleted from the PPA, but their files are still on Launchpad, and their `.dsc`s verify against
the same upload key. PHP then compiles against them (`LIB_SOURCES` in `targets/focal.env`):

| Library | Version | What building against focal's own would change |
|---|---|---|
| libzip | 1.7.3 | focal ships libzip5 1.5.1 (`libzip.so.5`), while PPA hosts have the PPA's libzip4 1.7.3. `php<branch>-zip` would need a library apt will not add, and `ZipArchive` would lose methods |
| libgd2 | 2.3.3-12 or 2.3.3-13, per branch (below) | focal's 2.2.5 has no AVIF functions; the PPA's GD exposes them |
| pcre2 | 10.42-3 | PHP sets `PCRE2_EXTRA_ALLOW_LOOKAROUND_BSK` only when compiled against >= 10.38. Without it, a host's pcre2 10.39 or 10.40 rejects `\K` inside a lookaround |
| libxml2 | 2.9.14 | `LIBXML_VERSION` is compiled in |
| argon2 | 0~20190702 | the version `password_hash()` was built with |
| libzstd | 1.4.8 | not PHP's own dependencies, but the PPA's builds replaced focal's in its build chroot: libzstd1, libidn2-0 and libpcre3 at the chroot's upgrade, and libpcre3-dev with the build dependencies. They are built first, so the libraries after them build against them |
| libidn2 | 2.3.0 | (as above) |
| pcre3 | 8.45 | (as above) |

libgd differs by branch, following each branch's last focal build:

| Branch | Last focal build (Launchpad log) | libgd2 |
|---|---|---|
| 7.4 | 1:7.4.33-20 ([30700598](https://launchpad.net/~ondrej/+archive/ubuntu/php/+build/30700598)) | 2.3.3-13 |
| 8.0 | 1:8.0.30-13 ([30419480](https://launchpad.net/~ondrej/+archive/ubuntu/php/+build/30419480)) | 2.3.3-12 |
| 8.1 | 8.1.32-1 ([30419448](https://launchpad.net/~ondrej/+archive/ubuntu/php/+build/30419448)) | 2.3.3-12 |
| 8.2 | 8.2.28-1 ([30419423](https://launchpad.net/~ondrej/+archive/ubuntu/php/+build/30419423)) | 2.3.3-12 |
| 8.3 | 8.3.21-1 ([30700581](https://launchpad.net/~ondrej/+archive/ubuntu/php/+build/30700581)) | 2.3.3-13 |
| 8.4 | 8.4.7-1 ([30700612](https://launchpad.net/~ondrej/+archive/ubuntu/php/+build/30700612)) | 2.3.3-13 |
| 8.5 (trial) | never built for focal | 2.3.3-13, the newest the PPA built for focal |

The focal 2.3.3-13 upload's files are gone from Launchpad. It was a no-change backport of the same
Debian source as the jammy 2.3.3-13 upload, which is still published and verifies, so the jammy
upload stands in for it (`@jammy` in `FOCAL_LIBGD`). 2.3.3-13 dropped libraqm. Our builds' `libgd3`
links libraqm0 with -12 and not with -13, and neither links libheif or libavif, which matches the
packages in the PPA's build logs.

The libraries are built arch-only, as Launchpad's arm64 builders built them. libidn2's
`Build-Depends-Indep` alone would pull in texlive. The build log prints each runtime library's
`Depends`, for comparison with the PPA's.

Earlier releases (`clarity1`, 8.1 only) were built against five of these libraries, with libgd
2.3.3-9, which matched the 8.1.28 and 8.1.29 logs rather than the final 8.1.32 build. The current
set changes 8.1's binaries, hence the new `LOCAL_TAG`.

We learned why the libraries matter the hard way. A first build against focal's own libraries
passed every functional test. It was refused only by the install dry run on a canary host:
`php8.1-zip : Depends: libzip5`. It had also silently dropped GD's AVIF functions and pcre2's
`\K`-in-lookaround option.

The check that matters on a PPA host is apt's: will the new packages' dependencies resolve
against what the host already has? For each branch, the `Depends` and `Pre-Depends` of every
arm64 package in our bundle (31 to 35 packages per branch, from the first all-branches CI run) were
compared with the same packages in the PPA's last focal build log. They match: the same libraries
at the same version floors. The one difference is mod_php's, above.

The libraries go into the bundle so `scripts/test.sh` can install them on a clean focal. On hosts,
`host/install.sh` upgrades PHP packages only. Each host keeps its own libraries, which are the same
versions or newer, and ours sort below the PPA's, so apt never prefers them.

### mod_php and Apache

`libapache2-mod-php<branch>` is built against **focal's own apache2-dev 2.4.41**, not the PPA's.
The PPA's focal builds used apache2 2.4.63, apr 1.7.2, apr-util 1.6.3 and brotli 1.1.0 from
`ppa:ondrej/apache2`, whose focal files are all gone, so they cannot be rebuilt. The module is
built for Apache 2.4's module API, `apache2-api-20120211`, which focal's 2.4.41 and the PPA's 2.4.63
both provide. Its one packaging difference from the PPA's is `Depends: apache2-bin (>= 2.4.16)`
where the PPA's has a bare `apache2-bin`; any 2.4.41 or later meets it. CI tests it with focal's
2.4.41 only: Apache loads the module and serves a PHP page through it. If your hosts run the PPA's
Apache, simulate the install on one first.

### API parity

A build that passes on a clean focal proves little by itself. `scripts/parity_dump.php` lists every
function, class, method and constant of PHP's own extensions, plus the compiled-in library versions.
`scripts/test.sh` diffs that against `targets/<target>-php<branch>.parity`, and any difference
fails the build.

**No baseline ships with this repository:** it has to come from your own hosts. Dump one on a host
running the PHP you are replacing:

```bash
php8.1 scripts/parity_dump.php > targets/focal-php8.1.parity
```

Without a baseline, the check is skipped. Hosts with different libraries differ in a handful of
constants. For example, libcurl 7.81 adds 7 `CURLOPT_*` constants, and OpenSSL 3 drops
`OPENSSL_SSLV23_PADDING`. So take the baseline from a host on the same series.

### No phone-home

Since sury's packaging patch "Add minimal privacy preserving secure DNS telemetry" (0048 in php8.1,
2026-02-11; every branch carries it), php-fpm and mod_php send a DNS "version check" at startup. It
is an encrypted UDP/53 query carrying the package name and version, sent to `telemetry.sury.org`.
`debian/rules` says it is "not enabled in build by default"; it is turned on only by
`/usr/lib/php/php-common.mk` from the `php-common` package.

With `SURY_TELEMETRY=off`, the default, `build.sh` empties that file in the build container before
building PHP, which compiles the call out. No source is changed. `test.sh` fails the build if
`php-fpm<branch>` or the mod_php module still contains the host name.

Hosts that run the PPA's or packages.sury.org's own builds from February 2026 onward send this query.

### PHP 8.5: a trial

The PPA never built php8.5 for focal. Its build dependencies' version floors are all met by focal,
so CI builds and tests it, but it may fail, and it is never released. It builds and passes the
same tests as the other branches, mod_php included. Focal's ICU is 66, so `IntlListFormatter`
exists but supports only `TYPE_AND` and `WIDTH_WIDE`: `TYPE_OR`, `TYPE_UNITS`, `WIDTH_SHORT` and
`WIDTH_NARROW` need ICU >= 67. The test prints which applies.

## Pipeline

| Step | Where | What it guarantees |
|---|---|---|
| `scripts/fetch.sh` | anywhere | downloads the pinned `.dsc` and tarballs into `src/<name>/<version>/`: from Launchpad, or for a `+debsuryorg` pin from packages.sury.org through `scripts/sury.py`, which verifies `InRelease` with `gpgv` against `keys/debsuryorg-archive-key.asc` (fingerprint `SURY_ARCHIVE_KEY_FPR`) and every file against the signed index |
| `scripts/build.sh` | ubuntu:<series>, target arch | the `.dsc` must verify with `gpgv` against `keys/ondrej-ppa-upload-key.asc` (Ondřej Surý's "Automated PPA Upload Key"), whose fingerprint must equal `UPLOAD_KEY_FPR`. `dpkg-source` checks every file against the signed checksums, then `dpkg-buildpackage` runs |
| `scripts/test.sh` | a fresh ubuntu:<series> | installs the target's package set (`TEST_PACKAGES` and the branch's `PHP_EXTENSIONS`) from `dist/`, plus apache2 from the archive, then checks: the version and fix floor; that the changelog records the fix; for 8.2 and later, `PHP_VERSION`; the modules; `php-fpm<branch> -t`; a smoke script; mod_php serving a page; no telemetry; API parity |
| `scripts/package.sh` | anywhere | one bundle per branch/series/arch: the `.debs`, `SHA256SUMS` and `BUILDINFO` (input checksums, commit, builder image), plus the bundle's `.sha256` |
| `scripts/test_install.sh` | a fresh ubuntu:<series> | runs `host/install.sh simulate` against the bundle, with the bundle's packages installed, and checks that it refuses a wrong sha256 |
| `scripts/upload.sh` | anywhere with AWS credentials | dry run by default. `--apply` uploads to `s3://$S3_BUCKET/$S3_PREFIX/php<branch>/<version>/`, and refuses to replace an existing object. `--presign` prints a time-limited download URL |
| `host/install.sh` | the target host, as root | `simulate` or `apply`; see [Installing on a host](#installing-on-a-host) |

A bundle is named `php-backports_<version>_<series>_<arch>.tar`, for example
`php-backports_7.4.33-31+ubuntu20.04.1~clarity2_focal_arm64.tar`. The version names the branch, so
bundles of different branches never share a name. Any epoch is dropped, as in a `.deb`'s name.

### Building locally

You need Docker. The build tree goes on the host disk (about 2.5 GB), and the build dependencies
take about another 1.3 GB inside Docker's disk.

```bash
make build test package ARCH=arm64                   # focal, PHP 8.1; about 20-40 minutes on 8 cores
make build test package PHP_BRANCH=8.3 ARCH=amd64    # another branch
make build test package TARGET=resolute ARCH=arm64   # resolute, PHP 8.1 (8.2 and 8.3 also build)
make test-install                                    # install.sh simulate against the bundle
make upload [PHP_BRANCH=8.3] [TARGET=resolute]       # dry run
make upload APPLY=1 && make presign
```

`CONTAINER=<name>` names the build or test container, so a disk watchdog can stop it.

### CI

`.github/workflows/release.yml` builds, tests and packages on GitHub's runners, arm64
(`ubuntu-24.04-arm`) and amd64 (`ubuntu-24.04`):
- **build:** focal x 7.4, 8.0, 8.1, 8.2, 8.3 and 8.4, and resolute x 8.1, on both architectures,
  plus resolute x 8.2 and 8.3 on arm64: 16 jobs. Each also runs `make test-install`.
- **trial:** focal x 8.5 on both architectures. It is allowed to fail, and its bundles are kept as
  run artifacts only.

Pushing a `v*` tag publishes the 16 bundles, their `.sha256` files and `install.sh` as a GitHub
Release, each bundle with a build provenance attestation. It never publishes the trial. It builds
with `LOCAL_TAG=clarity3`, so its versions never collide with a private build of the same revision
or with the `clarity1` and `clarity2` releases.

A tag ending in `-rc<N>` (`v2026.12-security-clarity3-rc1`) publishes a **pre-release** instead, never
marked latest, for testing a release before it is final. Its packages are versioned
`<LOCAL_TAG>~rc<N>`, such as `8.1.34-20+ubuntu26.04.1~clarity3~rc1`. `~` sorts before the end of
the string, so they sort below the final release's (`~clarity3`) and never share its version: a
host that installed the pre-release upgrades to the final release with `install.sh` as usual.

`.github/workflows/watch.yml` is the daily check described next.

### Watching packages.sury.org

Every day at 14:37 UTC, `scripts/sury_watch.py` compares every pin (`branches/*.env`, and
php-defaults in `config.env`) with the newest build on packages.sury.org. It verifies the signed
index as `fetch.sh` does. If anything is newer, it opens one issue labelled `sury-watch`, listing the
versions, the changelog entries since each pin, and the CVE and GHSA ids they name. If they name any,
the title starts with "Security" and the issue is also labelled `security`.

- **It only reports.** It changes no pin, builds nothing and releases nothing.
- **Close the issue if no release is needed.** Those builds are not reported again; the next ones are.
  If more builds appear while the issue is open, it gets a comment and a new description. Once
  every pin is the newest build, the watch closes it.
- **"No CVE named" is not proof.** A fix can be listed without its id. Read the changelog.
- **A failed run means the watch cannot be trusted**, not that a build is waiting: the index is
  unreachable, unverifiable or older than 14 days, a source is missing, or jammy lags the other
  series. GitHub emails whoever last changed the cron line in `watch.yml`.
- **It can stop silently.** GitHub disables scheduled workflows in a public repository after 60 days
  without repository activity. `gh workflow enable watch.yml` turns it back on.

```bash
python3 -I scripts/sury_watch.py    # dry run: prints the issue it would open (needs gpgv)
bash scripts/selftest.sh            # offline checks of the watch, the version helpers and the fix floors
```

### GitLab CI

`.gitlab-ci.yml` runs build, test and package for each target on GitLab's hosted arm64 runners,
for one branch, `PHP_BRANCH` (8.1):
- builds on `$BUILD_RUNNER_TAG` (default `saas-linux-medium-arm64`, 4 vCPU / 16 GB);
- the rest on `saas-linux-small-arm64`.

A 2 GB runner runs out of memory on this build.

Each target has its own manual upload job on the default branch. It authenticates with GitLab OIDC
as an IAM role that only that branch can assume, and that may only `PutObject` under the bucket's
prefix, so no AWS keys are stored in CI. `aws/setup.sh` creates the bucket and the role. It is a
dry run by default; `--apply` makes the changes. It needs `GITLAB_PROJECT_PATH`, `S3_BUCKET` and
`AWS_REGION_NAME`. Then set `AWS_ROLE_ARN` as a CI/CD variable.

## Installing on a host

### Prebuilt bundles

Each [release](https://github.com/clarity-tech/php-focal-backports/releases) carries a bundle for
each branch and target, on arm64 and amd64, with its sha256, all built by the release workflow.
Pick the bundle for your host's branch, series and architecture. Check where a bundle came from
before you trust it:

```bash
gh attestation verify <bundle>.tar --repo clarity-tech/php-focal-backports
```

Then install with the release's asset URL and sha256, as below. If you would rather not trust
our builds, build your own; that is what the rest of this README is for.

### Your own builds

The bucket stays private. Hosts fetch the bundle through a pre-signed URL, so no instance role
needs S3 access:

```bash
bash install.sh simulate '<bundle URL>' <bundle sha256>
bash install.sh apply    '<bundle URL>' <bundle sha256>
```

The same `install.sh` works for every branch. It reads the branch from the bundle (its one
`php<branch>-common` package) and upgrades the host's packages of that branch, mod_php and the
embed SAPI included. A host with two branches installed takes two bundles, one run each.

It refuses to install unless all of these hold:

- the bundle's sha256 matches, and every package inside matches `SHA256SUMS`;
- the bundle is for this host's architecture and Ubuntu release;
- the bundle is at or above its branch's fix floor, which `install.sh` keeps in its own table
  rather than trusting the bundle;
- the host runs the PPA's (or packages.sury.org's) build of that branch, not Ubuntu's own, such as
  focal's php7.4 7.4.3, which Ubuntu fixes itself;
- the bundle's version is not lower than the host's, so it never downgrades;
- every package of that branch the host has is in the bundle, so there is no partial upgrade;
- apt's dry run removes nothing and changes nothing but those packages, plus `php-common` if the
  host's is older than the new packages need.

`php<branch>-dev` is upgraded with the rest. One exception: a **Debian** build of it (a version
naming `debian<N>` or `~deb<N>u`), force-installed from another distribution, is **removed** instead,
because its dependencies leave apt unable to resolve anything. It holds only build headers. If you
build PECL extensions, reinstall it from the bundle afterwards (with `libpcre2-dev`).

Modified config files are kept, so pool and `php.ini` edits survive, including a temporary stopgap.
Separately built extensions (mongodb, redis, igbinary, msgpack, opentelemetry) are not touched: they
depend on the PHP API version, which a patch update within a branch keeps. Afterwards it checks:

- the version is at or above the fix floor;
- if the branch's FPM is installed, the FPM master runs the new binary;
- if mod_php is installed and Apache is running, no Apache process still maps the old module (it
  reloads Apache gracefully if one does);
- local HTTP codes match the run before the upgrade;
- nginx logged no upstream errors.

Long-running PHP processes (queue workers, supervisor programs) keep the old binary until they are
restarted. The script lists any it finds.

**Roll out one host at a time, canary first.** Start with a non-production host on the same series
that runs your real workload, then each production node in turn. **Snapshot each production node
first:** the PPA has deleted its old focal packages, so there is nothing to downgrade to.

## Keeping releases

Treat the upload bucket as temporary: `aws/setup.sh` gives it a 60-day expiry. Keep the durable
copy of each bundle you install, with its `.sha256`, somewhere permanent, such as a package
registry. Builds are not byte-reproducible, so a later rebuild of the same version is different
bytes. Also archive `src/`, every signed `.dsc` and tarball: packages.sury.org keeps only the
current build of each source, so a `+debsuryorg` pin stops resolving at sury's next upload. Each
GitHub Release carries them as `php-backports-sources_<tag>.tar`, with a `SHA256SUMS`. To rebuild
without downloading, unpack that tar into `src/` and run the container step of `make build`
(`scripts/build.sh`) without `fetch`; it still checks every `.dsc` against the upload key.

## Adding the next fix

The [daily watch](#watching-packagessuryorg) reports new builds. For each affected branch, bump
`PHP_SOURCE_VERSION` in `branches/<branch>.env` to packages.sury.org's new jammy build
(`+debsuryorg22.04.1+1`), and php-defaults in `config.env` if it has moved too: sury.org serves only
the newest of each. If the build carries a security fix, also raise `FIX_FLOOR` (and `FIX_UPSTREAM`
for 8.2 and later), and the same floor in `host/install.sh`'s table; `scripts/selftest.sh` and
`scripts/test.sh` fail if the two disagree. Leave the floor alone for a build without one. Then bump
`LOCAL_TAG` and build, test, package and upload.

**The next bump changes behaviour, so say so in its release notes.** These bundles stay on the
2026-12-17 builds because sury's builds of 2026-12-27 (`-44`, `-38`, `-21`, and `-2` for 8.2 and
later) name no CVE. Expect any later build to carry their changes:
- **8.2 and later use the system's timezone when `date.timezone` is not set.** Until then they used
  UTC. A host that is not on UTC and relies on that default must set `date.timezone = UTC` first.
- `systemctl reload php<branch>-fpm` tests the configuration first, so a mistake fails the reload
  instead of stopping FPM.
- php-defaults 109: when Apache runs the prefork MPM and has no working PHP module enabled,
  installing `php-common` enables an installed mod_php, unless an administrator disabled it.

If the uploads start being signed by a different key, the build fails at the signature check.
Replace `keys/ondrej-ppa-upload-key.asc` and `UPLOAD_KEY_FPR` together, and only after confirming
the new fingerprint is registered to the uploader's Launchpad account
(`https://api.launchpad.net/1.0/~ondrej/gpg_keys`).

## Why not ...

- **sury's Debian 11 (bullseye) packages**, which share focal's glibc 2.31? They were still pre-fix
  on arm64. Mixing distributions' dependency trees on a production host is also a worse risk than
  rebuilding the same maintainer's source for the right series.
- **Upgrading the OS?** That is the real fix. This project buys the time to do it properly.

## Licences

This repository holds only build, test and install tooling, released under the MIT License (see
[LICENSE](LICENSE)). The PHP sources and their Debian packaging are downloaded from Launchpad or
packages.sury.org at build time. They are not included here (each release attaches the exact
sources its bundles were built from), and they keep their own licences: the PHP License, and the
packaging's own terms. `keys/` holds the maintainer's public upload key and packages.sury.org's
public archive signing key.
