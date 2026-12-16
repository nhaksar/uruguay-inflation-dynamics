"""Stage 1: download every raw source listed in config/sources.yaml into data/raw/.

Files are saved byte-for-byte. A manifest (data/raw/MANIFEST.csv) records the URL,
UTC retrieval time, size and SHA-256 of each file. Any failed download stops the
run with a non-zero exit code so `make` fails loudly.

Usage:
    python src/01_download.py            # download only files that are missing
    python src/01_download.py --refresh  # re-download everything (new data vintage)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import ssl
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import truststore

truststore.inject_into_ssl()  # BCU omits its intermediate cert; the OS store resolves it

import certifi  # noqa: E402
import requests  # noqa: E402  (must follow truststore injection)
import yaml  # noqa: E402
from requests.adapters import HTTPAdapter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
MANIFEST = RAW_DIR / "MANIFEST.csv"
CONFIG = ROOT / "config" / "sources.yaml"
BCU_HOST = "https://www.bcu.gub.uy/"
BCU_INTERMEDIATES = ROOT / "config" / "certs" / "bcu_intermediates.pem"
USER_AGENT = "Mozilla/5.0 (research data download; uruguay-inflation-dynamics)"
DEFAULT_MIN_BYTES = 500
RETRIES = 3


class DownloadError(RuntimeError):
    pass


class BcuAdapter(HTTPAdapter):
    """Verify BCU against certifi plus the intermediates its server fails to send.

    Only machines whose OS trust store lacks the Abitab/Certum intermediates need this: truststore
    cannot fetch them (no AIA chasing), so the chain breaks. The intermediates are public CA certs
    that chain to Certum Trusted Network CA, which certifi trusts.
    """

    def init_poolmanager(self, *args, **kwargs):
        context = ssl.create_default_context(cafile=certifi.where())
        context.load_verify_locations(cafile=str(BCU_INTERMEDIATES))
        kwargs["ssl_context"] = context
        super().init_poolmanager(*args, **kwargs)


def load_sources() -> list[dict]:
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    sources = []
    for group, entries in config.items():
        for entry in entries:
            sources.append({**entry, "group": group})
    ids = [source["id"] for source in sources]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"Duplicate source ids in {CONFIG}: {sorted(duplicates)}")
    return sources


def encode_url(url: str) -> str:
    """Percent-encode spaces and accents while keeping URL structure and existing escapes."""
    return urllib.parse.quote(url, safe=":/?&=%+,()@;~*'!$")


def looks_like_html_error(content: bytes, dest: Path) -> bool:
    if dest.suffix.lower() in {".html", ".htm"}:
        return False
    head = content[:512].lstrip().lower()
    return head.startswith(b"<!doctype html") or head.startswith(b"<html")


def fetch(session: requests.Session, source: dict) -> bytes:
    url = encode_url(source["url"])
    headers = {"User-Agent": USER_AGENT}
    if "accept" in source:
        headers["Accept"] = source["accept"]
    last_error: Exception | None = None
    for attempt in range(1, RETRIES + 1):
        try:
            if source.get("method") == "post_form":
                response = session.post(url, data=source["form"], headers=headers, timeout=180)
            else:
                response = session.get(url, headers=headers, timeout=180)
            response.raise_for_status()
            return response.content
        except requests.RequestException as error:
            last_error = error
            time.sleep(2 * attempt)
    raise DownloadError(f"{source['id']}: {RETRIES} attempts failed for {url}: {last_error}")


def validate(source: dict, content: bytes, dest: Path) -> None:
    min_bytes = source.get("min_bytes", DEFAULT_MIN_BYTES)
    if len(content) < min_bytes:
        raise DownloadError(
            f"{source['id']}: response has {len(content)} bytes (< {min_bytes}); "
            f"first bytes: {content[:200]!r}"
        )
    if looks_like_html_error(content, dest):
        raise DownloadError(f"{source['id']}: got an HTML page instead of data from {source['url']}")


def read_manifest() -> dict[str, dict]:
    if not MANIFEST.exists():
        return {}
    with MANIFEST.open(newline="", encoding="utf-8") as handle:
        return {row["id"]: row for row in csv.DictReader(handle)}


def write_manifest(rows: dict[str, dict]) -> None:
    fields = ["id", "group", "dest", "url", "retrieved_utc", "bytes", "sha256"]
    with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for source_id in sorted(rows):
            writer.writerow({field: rows[source_id][field] for field in fields})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="re-download files that already exist")
    parser.add_argument("--only", nargs="*", help="download only these source ids")
    args = parser.parse_args()

    sources = load_sources()
    if args.only:
        unknown = set(args.only) - {source["id"] for source in sources}
        if unknown:
            raise SystemExit(f"Unknown source ids: {sorted(unknown)}")
        sources = [source for source in sources if source["id"] in args.only]

    manifest = read_manifest()
    session = requests.Session()
    session.mount(BCU_HOST, BcuAdapter())
    failures = []
    for source in sources:
        dest = RAW_DIR / source["dest"]
        if dest.exists() and not args.refresh and source["id"] in manifest:
            print(f"[skip] {source['id']:28s} exists ({dest.relative_to(ROOT)})")
            continue
        try:
            content = fetch(session, source)
            validate(source, content, dest)
        except DownloadError as error:
            failures.append(str(error))
            print(f"[FAIL] {error}", file=sys.stderr)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        manifest[source["id"]] = {
            "id": source["id"],
            "group": source["group"],
            "dest": source["dest"],
            "url": source["url"],
            "retrieved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        }
        print(f"[ ok ] {source['id']:28s} {len(content):>10,d} bytes -> {dest.relative_to(ROOT)}")
        write_manifest(manifest)

    if failures:
        print(f"\n{len(failures)} download(s) failed:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
