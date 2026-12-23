#!/usr/bin/env python3
"""Re-run formal checks for the weak-BSD Lean export.

Python is only the runner. The proof check is performed by Lean's kernel, and
scope matching is performed by Lean's comparator. This script downloads the
public MIT exports, verifies published SHA-256 hashes, then invokes those tools.
The BSD solution export is large (about 1.15 GB compressed / 9.33 GB expanded).

Prerequisites:
  * zstd
  * Lean v4.36.0's leanchecker
  * `lake comparator` available in a Lean project (or --skip-comparator)

Run on a machine with ample memory and disk. MIT reports using 370 GB RAM
check machines for this verification. This script does not claim success unless
the kernel check and comparator both exit successfully.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

BASE = "https://math.mit.edu/~drew/openai-bsd/exports"
COMMIT = "25d68c071b4859f800ddbe07a3d51f37830104d2"
CONFIG_URL = (
    "https://raw.githubusercontent.com/openai/math/"
    + COMMIT
    + "/lean/ComparatorChallenges/BSD.json"
)
FILES = {
    "solution": {
        "name": "BSD-solution.ndjson.zst",
        "url": f"{BASE}/BSD-solution.ndjson.zst",
        "compressed_sha256": "c2327151e29c760b517d08201c5c254d08d567b52db6d2eed7fefb0361396481",
        "plain_sha256": "f66afb7644f13b6a445796484080d253efd4f4417edd397941f5989379419e7e",
    },
    "challenge": {
        "name": "BSD-challenge.ndjson.zst",
        "url": f"{BASE}/BSD-challenge.ndjson.zst",
        "compressed_sha256": "a85a9f4a42badaa2f3c64eadf2e33788374a36e232bd9f61d573ffcb6980aef3",
        "plain_sha256": "13da703ca49ddd72d4c15e900abb12a7814aae1aeb587e7a3aa1ab32c53cca3f",
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".partial")
    print(f"Downloading {url} -> {dest}", flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": "bsd-formal-check/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response, tmp.open("wb") as out:
        total = response.headers.get("Content-Length")
        size = 0
        while True:
            block = response.read(8 * 1024 * 1024)
            if not block:
                break
            out.write(block)
            size += len(block)
            if total:
                print(f"  downloaded {size / 1e9:.2f}/{int(total) / 1e9:.2f} GB", flush=True)
    tmp.replace(dest)


def run(command: list[str], cwd: Path | None = None) -> None:
    print("+ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workdir", type=Path, default=Path("bsd-lean-check"),
        help="Directory for downloads and expanded exports (default: ./bsd-lean-check)",
    )
    parser.add_argument(
        "--project-dir", type=Path, default=Path.cwd(),
        help="Lean project directory where `lake comparator` is available",
    )
    parser.add_argument(
        "--skip-comparator", action="store_true",
        help="Only run the kernel checker; this does NOT establish that the theorem matches BSD",
    )
    parser.add_argument(
        "--preflight", action="store_true",
        help="Check required commands and resources without downloading proof files",
    )
    args = parser.parse_args()

    required = ["zstd", "leanchecker"]
    missing = [tool for tool in required if shutil.which(tool) is None]
    if not args.skip_comparator and shutil.which("lake") is None:
        missing.append("lake")

    mem_gib = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                mem_gib = int(line.split()[1]) / (1024 * 1024)
                break
    except OSError:
        pass
    if mem_gib is not None:
        print(f"Detected RAM: {mem_gib:.1f} GiB; MIT reports 370 GB for its check machines.")

    if missing:
        print("CANNOT RUN: missing required executable(s): " + ", ".join(missing), file=sys.stderr)
        print("Install Lean v4.36.0 (including leanchecker), zstd, and the comparator tooling first.", file=sys.stderr)
        return 2
    if args.preflight:
        print("Preflight passed. No proof files were downloaded or checked.")
        return 0

    workdir = args.workdir.resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    for kind, item in FILES.items():
        compressed = workdir / item["name"]
        expanded = workdir / item["name"].removesuffix(".zst")
        if not compressed.exists():
            download(item["url"], compressed)
        actual = sha256(compressed)
        if actual != item["compressed_sha256"]:
            raise RuntimeError(f"Compressed SHA-256 mismatch for {compressed}: {actual}")
        print(f"Compressed SHA-256 PASS: {compressed.name}")
        if not expanded.exists():
            run(["zstd", "-d", "-f", str(compressed), "-o", str(expanded)])
        actual = sha256(expanded)
        if actual != item["plain_sha256"]:
            raise RuntimeError(f"Expanded SHA-256 mismatch for {expanded}: {actual}")
        print(f"Expanded SHA-256 PASS: {expanded.name}")
        paths[kind] = expanded

    # The kernel verifies declarations/proof terms. It does not by itself
    # establish that the top-level theorem is the intended BSD statement.
    run(["leanchecker", "--from-export", str(paths["solution"])])
    print("Lean kernel accepted the solution export.")

    if args.skip_comparator:
        print("INCOMPLETE: kernel check passed, but theorem-statement matching was skipped.")
        print("This is not a complete weak-BSD verification result.")
        return 3

    config = workdir / "BSD.json"
    if not config.exists():
        download(CONFIG_URL, config)
    project_dir = args.project_dir.resolve()
    run([
        "lake", "comparator", "--config", str(config),
        "--challenge-from-export", str(paths["challenge"]),
        "--solution-from-export", str(paths["solution"]),
    ], cwd=project_dir)
    print("PASS: Lean kernel accepted the export and comparator matched it to the BSD challenge.")
    print("This verifies the formalized weak-BSD statement, not the full leading-coefficient formula.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f"CHECK FAILED: command exited with status {exc.returncode}: {exc.cmd}", file=sys.stderr)
        raise SystemExit(exc.returncode or 1)
    except Exception as exc:
        print(f"CHECK FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
