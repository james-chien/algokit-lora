#!/usr/bin/env python3
"""Prepare a Docker build context from the latest stable upstream release."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "https://github.com/algorandfoundation/algokit-lora.git"
LATEST_RELEASE = "https://api.github.com/repos/algorandfoundation/algokit-lora/releases/latest"
STABLE_VERSION = r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"


def version_parts(version):
    return tuple(map(int, version.split(".")))


def package_version(directory):
    return json.loads((directory / "package.json").read_text(encoding="utf-8"))["version"]


def latest_tag():
    request = Request(LATEST_RELEASE, headers={"Accept": "application/vnd.github+json", "User-Agent": "algokit-lora-docker"})
    with urlopen(request, timeout=30) as response:
        tag = json.load(response)["tag_name"]
    if not re.fullmatch(rf"v{STABLE_VERSION}", tag):
        raise ValueError(f"Expected a stable vMAJOR.MINOR.PATCH tag, got {tag!r}")
    return tag


def main():
    tag = latest_tag()
    version = tag[1:]
    local = package_version(ROOT)
    # A prerelease of the same base version precedes the stable release.
    local_match = re.fullmatch(rf"({STABLE_VERSION})(-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?", local)
    if local_match is None:
        raise ValueError(f"Unsupported checkout version: {local!r}")
    current = (*version_parts(local_match[1]), local_match[2] is None)
    latest = (*version_parts(version), True)
    if latest <= current:
        print(f"GitHub reports {tag}. The checkout is at {local}. Build context: {ROOT}")
        return

    builds = ROOT / "docker-build"
    destination = builds / tag
    if destination.exists():
        if package_version(destination) != version or not (destination / "Dockerfile").is_file():
            raise ValueError(f"Existing build context is incomplete: {destination}")
        print(f"{tag} is already prepared. Build context: {destination}")
        return

    builds.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=builds) as staging:
        checkout = Path(staging) / "source"
        subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", tag, "--", UPSTREAM, str(checkout)],
            check=True,
        )
        if package_version(checkout) != version:
            raise ValueError(f"package.json does not match release tag {tag}")
        revision = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
        template = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        marker = "ARG SOURCE_REVISION=unknown\n"
        if template.count(marker) != 1:
            raise ValueError("The Dockerfile must define one SOURCE_REVISION default")
        (checkout / "Dockerfile").write_text(
            template.replace(marker, f"ARG SOURCE_REVISION={revision}\n"), encoding="utf-8"
        )
        shutil.copyfile(ROOT / ".dockerignore", checkout / ".dockerignore")
        (checkout / "docker").mkdir(exist_ok=True)
        shutil.copyfile(ROOT / "docker/nginx.conf", checkout / "docker/nginx.conf")
        checkout.rename(destination)

    print(f"Prepared {tag}. Build context: {destination}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"Update failed: {error}")
