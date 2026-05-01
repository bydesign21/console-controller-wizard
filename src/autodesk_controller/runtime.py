from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path


def swift_build_env(project_root: Path) -> dict[str, str]:
    env = os.environ.copy()
    developer_dir = _preferred_developer_dir()
    if developer_dir:
        env["DEVELOPER_DIR"] = developer_dir

    env["CLANG_MODULE_CACHE_PATH"] = str(project_root / ".swift-clang-module-cache")
    env["SWIFTPM_MODULECACHE_OVERRIDE"] = str(project_root / ".swiftpm-module-cache")
    return env


def _preferred_developer_dir() -> str | None:
    current = os.environ.get("DEVELOPER_DIR")
    if current:
        return current

    if platform.system().lower() != "darwin":
        return None

    for candidate in (
        "/Applications/Xcode.app/Contents/Developer",
        "/Applications/Xcode-beta.app/Contents/Developer",
    ):
        if Path(candidate).exists():
            return candidate

    return None


def run_cmd(
    cmd: list[str],
    *,
    env: dict[str, str] | None = None,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        check=True,
        env=env,
        text=True,
        capture_output=capture_output,
    )


def command_exists(name: str) -> bool:
    return shutil.which(name) is not None
