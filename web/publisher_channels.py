"""Publisher version indexes for catalog projects without GitHub Releases."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from xml.etree import ElementTree


def archives(pattern):
    def parse(body):
        return re.findall(r'href="(?:[^"]*/)?' + pattern + '"', body)
    return parse


def maven(body):
    return [node.text for node in ElementTree.fromstring(body).findall("versioning/versions/version")]


def python_releases(body):
    return [item["name"].removeprefix("Python ") for item in json.loads(body)
            if item["is_published"] and re.match(r"^Python \d+\.", item["name"])]


def crate_versions(body):
    return [v["num"] for v in json.loads(body)["versions"]]


MAVEN = "https://repo.maven.apache.org/maven2/org/bouncycastle/"
MOZILLA = "https://product-details.mozilla.org/1.0/"
CRATES = "https://crates.io/api/v1/crates/"
GNUTLS = "https://www.gnupg.org/ftp/gcrypt/gnutls/"


def gnutls_versions(body):
    versions = set()
    source = archives(r"gnutls-([0-9]+(?:\.[0-9]+)+)\.tar\.(?:xz|bz2|gz)")
    for series in sorted(set(archives(r"(v[0-9]+\.[0-9]+)/?")(body))):
        versions.update(published_versions(GNUTLS + series + "/", source))
    return versions


CHANNELS = {
    "https://android.googlesource.com/platform/frameworks/base": [
        ("https://source.android.com/docs/setup/reference/build-numbers?hl=en",
         lambda b: re.findall(r"<td>\s*(android-(?:security-)?[0-9.]+_r[0-9a-z.]+)\s*</td>", b))],
    "https://firefox-source-docs.mozilla.org/security/nss": [
        ("https://archive.mozilla.org/pub/security/nss/releases/",
         archives(r"(NSS_[0-9]+(?:_[0-9]+)+_RTM)/"))],
    "https://git.lysator.liu.se/nettle/nettle": [
        ("https://ftp.gnu.org/gnu/nettle/", archives(r"nettle-([0-9]+(?:\.[0-9]+)+)\.tar\.gz"))],
    "https://gitlab.com/gnutls/gnutls": [(GNUTLS, gnutls_versions)],
    "https://github.com/bcgit/bc-csharp": [("https://api.nuget.org/v3-flatcontainer/bouncycastle.cryptography/index.json",
                         lambda b: json.loads(b)["versions"])],
    "https://github.com/bcgit/bc-java": [(MAVEN + name + "/maven-metadata.xml", maven)
                      for name in ("bcprov-jdk18on", "bctls-jdk18on")],
    "https://github.com/chromium/chromium": [("https://chromiumdash.appspot.com/fetch_releases?channel=Stable&platform=Linux&num=100",
                           lambda b: [row["version"] for row in json.loads(b)])],
    "https://github.com/mozilla/gecko-dev": [(MOZILLA + f"firefox_history_{kind}_releases.json", lambda b: json.loads(b).keys())
                          for kind in ("major", "stability")],
    "https://github.com/golang/crypto": [("https://proxy.golang.org/golang.org/x/crypto/@v/list", str.splitlines)],
    "https://github.com/golang/go": [("https://go.dev/dl/?mode=json&include=all", lambda b: [r["version"] for r in json.loads(b)])],
    "https://github.com/gpg/libgcrypt": [("https://gnupg.org/ftp/gcrypt/libgcrypt/", archives(r"libgcrypt-([0-9][\w.-]*)\.tar\.bz2"))],
    "https://github.com/mir-evgenii/liboqs-php": [("https://repo.packagist.org/p2/mir-evgenii/liboqs-php.json",
                               lambda b: [r["version"] for r in json.loads(b)["packages"]["mir-evgenii/liboqs-php"]])],
    "https://github.com/openjdk/jdk": [("https://jdk.java.net/archive/", archives(r"openjdk-([0-9][\w.+-]*)_linux-x64_bin\.tar\.gz"))],
    "https://github.com/openssh/openssh-portable": [("https://cdn.openbsd.org/pub/OpenBSD/OpenSSH/portable/",
                                  archives(r"openssh-([0-9][\w.-]*)\.tar\.gz"))],
    "https://github.com/pyca/cryptography": [("https://pypi.org/pypi/cryptography/json",
                           lambda b: [v for v, files in json.loads(b)["releases"].items() if files])],
    "https://github.com/python/cpython": [("https://www.python.org/api/v2/downloads/release/?is_published=true", python_releases)],
    "https://github.com/randombit/botan": [("https://botan.randombit.net/releases/", archives(r"Botan-([0-9][\w.-]*)\.(?:tar\.xz|tgz)"))],
    "https://github.com/rustcrypto/kems": [(CRATES + "ml-kem", crate_versions)],
    "https://github.com/rustcrypto/signatures": [(CRATES + name, crate_versions) for name in ("ml-dsa", "slh-dsa")],
}


def published_versions(url, parse):
    body = subprocess.check_output(["curl", "-fsSL", "--retry", "2", "--max-time", "45",
                                    "-A", "pq-atlas release review", url], text=True)
    versions = set(parse(body))
    if not versions or not all(isinstance(v, str) and v.strip() for v in versions):
        raise ValueError(f"Empty or invalid publisher index: {url}")
    return versions


@contextmanager
def publisher_state(path):
    # Serialize the read, comparison and replacement so overlapping runs cannot lose observations.
    with Path(str(path) + ".lock").open("a") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        seen = json.loads(path.read_text()) if path.exists() else {}
        if not isinstance(seen, dict) or not all(isinstance(v, list) and all(isinstance(i, str) for i in v)
                                                 for v in seen.values()):
            raise ValueError(f"Invalid publisher state: {path}")
        yield seen
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
            json.dump(seen, tmp, sort_keys=True)
            tmp.write("\n")
        os.replace(tmp.name, path)


def compare(repo, checked, writer, state):
    success = True
    for url, parse in CHANNELS[repo]:
        prefix = [repo, checked]
        if state is None:
            writer.writerow(prefix + ["publisher index (supply --publisher-state to compare)", "", "", url])
            continue
        try:
            versions = published_versions(url, parse)
        except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError, subprocess.CalledProcessError) as exc:
            print(f"{url}: {exc}", file=sys.stderr)
            writer.writerow(prefix + ["publisher lookup failed", "", "", url])
            success = False
            continue
        previous = set(state.get(url, []))
        additions = sorted(versions - previous)
        if url not in state:
            writer.writerow(prefix + ["publisher baseline recorded", "", "", url])
        elif not additions:
            writer.writerow(prefix + ["no new publisher versions", "", "", url])
        else:
            for version in additions:
                writer.writerow(prefix + ["newly observed publisher version", version, "", url])
        state[url] = sorted(previous | versions)
    return success
