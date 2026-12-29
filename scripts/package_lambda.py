"""Build a Linux-compatible Lambda zip for the ClaimPaw FastAPI app."""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BUILD = DIST / "lambda"
ZIP_PATH = DIST / "claimpaw-api.zip"
LAMBDA_IMAGE = "public.ecr.aws/lambda/python:3.13"


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def remove_tree(path: Path) -> None:
    if not path.exists():
        return
    for item in path.rglob("*"):
        item.chmod(0o666 if item.is_file() else 0o777)
    path.chmod(0o777)
    shutil.rmtree(path, ignore_errors=False)


def docker_available() -> bool:
    try:
        subprocess.run(["docker", "version"], check=True, capture_output=True)
        return True
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False


def install_with_docker() -> None:
    run(
        [
            "docker",
            "run",
            "--rm",
            "--platform",
            "linux/amd64",
            "--entrypoint",
            "python",
            "-v",
            f"{ROOT}:/src",
            "-w",
            "/src",
            LAMBDA_IMAGE,
            "-m",
            "pip",
            "install",
            "--upgrade",
            "--target",
            "/src/dist/lambda",
            "-r",
            "/src/backend/requirements-lambda.txt",
        ]
    )


def install_with_pip() -> None:
    run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--upgrade",
            "--target",
            str(BUILD),
            "--platform",
            "manylinux2014_x86_64",
            "--implementation",
            "cp",
            "--python-version",
            "3.13",
            "--only-binary=:all:",
            "-r",
            str(ROOT / "backend" / "requirements-lambda.txt"),
        ]
    )


def main() -> None:
    remove_tree(BUILD)
    DIST.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True)

    if docker_available():
        install_with_docker()
    else:
        install_with_pip()

    package_src = ROOT / "backend" / "claimpaw"
    package_dst = BUILD / "claimpaw"
    remove_tree(package_dst)
    shutil.copytree(package_src, package_dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    sample_src = ROOT / "sample-data"
    sample_dst = BUILD / "sample-data"
    remove_tree(sample_dst)
    shutil.copytree(sample_src, sample_dst)

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in BUILD.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(BUILD).as_posix())

    print(f"Wrote {ZIP_PATH} ({ZIP_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
