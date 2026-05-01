from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from enum import StrEnum
from pathlib import Path

import typer
from rich import print

from autodesk_controller.bindings import (
    AppBindings,
    load_bindings,
    write_antimicrox_profile,
    write_macos_runtime_config,
)
from autodesk_controller.runtime import command_exists, run_cmd, swift_build_env
from autodesk_controller.ui import launch_ui

app = typer.Typer(invoke_without_command=True)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
APP_BINDINGS_DIR = PROJECT_ROOT / "bindings" / "apps"
PROFILES_DIR = PROJECT_ROOT / "profiles"
MACOS_HELPER_DIR = PROJECT_ROOT / "native" / "macos" / "ControllerMapper"


class InstallBackend(StrEnum):
    auto = "auto"
    flatpak = "flatpak"
    winget = "winget"
    dnf = "dnf"
    manual = "manual"


def check_cmd(cmd: list[str]) -> bool:
    try:
        run_cmd(cmd, capture_output=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def find_antimicrox() -> str | None:
    return (
        shutil.which("antimicrox")
        or shutil.which("antimicrox.exe")
        or shutil.which("io.github.antimicrox.antimicrox")
    )


def antimicrox_command() -> list[str] | None:
    existing = find_antimicrox()
    if existing:
        return [existing]

    if shutil.which("flatpak") and check_cmd(
        ["flatpak", "info", "io.github.antimicrox.antimicrox"]
    ):
        return ["flatpak", "run", "io.github.antimicrox.antimicrox"]

    return None


def install_antimicrox(backend: InstallBackend = InstallBackend.auto) -> bool:
    system = platform.system().lower()

    print("[yellow]AntiMicroX not found. Attempting install...[/yellow]")

    if backend == InstallBackend.manual:
        print("[yellow]Manual backend selected. Skipping auto-install.[/yellow]")
        return False

    if system == "windows":
        if backend not in {InstallBackend.auto, InstallBackend.winget}:
            print(f"[red]Backend {backend} is not valid on Windows.[/red]")
            return False

        try:
            run_cmd(
                [
                    "winget",
                    "install",
                    "--id",
                    "AntiMicroX.antimicrox",
                    "--exact",
                    "--accept-package-agreements",
                    "--accept-source-agreements",
                ]
            )
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

    if system == "linux":
        if backend in {InstallBackend.auto, InstallBackend.flatpak}:
            if shutil.which("flatpak"):
                try:
                    run_cmd(
                        [
                            "flatpak",
                            "install",
                            "-y",
                            "flathub",
                            "io.github.antimicrox.antimicrox",
                        ]
                    )
                    return True
                except (subprocess.CalledProcessError, FileNotFoundError):
                    return False
            if backend == InstallBackend.flatpak:
                print("[red]flatpak was selected, but it is not installed.[/red]")
                return False

        if backend in {InstallBackend.auto, InstallBackend.dnf}:
            if shutil.which("dnf"):
                try:
                    run_cmd(["sudo", "dnf", "install", "-y", "antimicrox"])
                    return True
                except (subprocess.CalledProcessError, FileNotFoundError):
                    return False
            if backend == InstallBackend.dnf:
                print("[red]dnf was selected, but it is not installed.[/red]")
                return False

        if shutil.which("apt"):
            print("[yellow]apt support needs a PPA or packaged release check.[/yellow]")
            return False

    if system == "darwin":
        print("[red]AntiMicroX is not officially supported on macOS.[/red]")
        print("[yellow]Using the native macOS backend instead.[/yellow]")
        return False

    return False


def bindings_path(app_name: str) -> Path:
    path = APP_BINDINGS_DIR / f"{app_name}.json"
    if not path.exists():
        print(f"[red]Bindings not found:[/red] {path}")
        print("Create the app binding config in bindings/apps before running.")
        raise typer.Exit(1)
    return path


def generated_antimicrox_profile_path(app_name: str, system: str) -> Path:
    return PROFILES_DIR / f"{app_name}.{system}.gamecontroller.amgp"


def generated_macos_config_path(app_name: str) -> Path:
    return PROFILES_DIR / f"{app_name}.darwin.json"


def generate_artifacts(app_name: str) -> tuple[AppBindings, list[Path]]:
    bindings = load_bindings(bindings_path(app_name))
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)

    outputs = [
        write_antimicrox_profile(
            bindings,
            generated_antimicrox_profile_path(app_name, "windows"),
            target_platform="windows",
        ),
        write_antimicrox_profile(
            bindings,
            generated_antimicrox_profile_path(app_name, "linux"),
            target_platform="linux",
        ),
        write_macos_runtime_config(bindings, generated_macos_config_path(app_name)),
    ]
    return bindings, outputs


def ensure_profile(app_name: str, system: str) -> Path:
    profile = generated_antimicrox_profile_path(app_name, system)
    if not profile.exists():
        _, _ = generate_artifacts(app_name)
    return profile


def build_macos_helper() -> Path:
    if not command_exists("swift"):
        print("[red]Swift toolchain not found.[/red]")
        raise typer.Exit(1)

    env = swift_build_env(PROJECT_ROOT)
    cmd = ["swift", "build", "-c", "release", "--package-path", str(MACOS_HELPER_DIR)]
    try:
        run_cmd(cmd, env=env)
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print("[red]Failed to build the macOS helper.[/red]")
        if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
            print(exc.stderr)
        raise typer.Exit(1)

    binary = MACOS_HELPER_DIR / ".build" / "release" / "controller-mapper"
    if not binary.exists():
        print(f"[red]Built helper not found:[/red] {binary}")
        raise typer.Exit(1)
    return binary


def run_macos_helper(app_name: str) -> None:
    _, _ = generate_artifacts(app_name)
    binary = build_macos_helper()
    run_cmd([str(binary), "run", str(generated_macos_config_path(app_name))])


def validate_macos_helper(app_name: str) -> None:
    _, _ = generate_artifacts(app_name)
    binary = build_macos_helper()
    run_cmd([str(binary), "validate", str(generated_macos_config_path(app_name))])


@app.callback()
def main(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand is None:
        launch_ui(PROJECT_ROOT, APP_BINDINGS_DIR, PROFILES_DIR)


@app.command()
def generate(app_name: str = typer.Argument("cad-general")) -> None:
    bindings, outputs = generate_artifacts(app_name)
    print(f"[green]Generated profiles for:[/green] {bindings.display_name}")
    for output in outputs:
        print(output)


@app.command()
def ui() -> None:
    launch_ui(PROJECT_ROOT, APP_BINDINGS_DIR, PROFILES_DIR)


@app.command()
def setup(
    no_install: bool = typer.Option(
        False,
        "--no-install",
        help="Do not attempt to install AntiMicroX automatically.",
    ),
    install_backend: InstallBackend = typer.Option(
        InstallBackend.auto,
        "--install-backend",
        case_sensitive=False,
        help="Installer backend to use: auto, flatpak, winget, dnf, manual.",
    ),
) -> None:
    system = platform.system().lower()

    if system == "darwin":
        print("[green]macOS detected.[/green] Native backend will be used.")
        if not command_exists("swift"):
            print("[red]Swift toolchain not found.[/red]")
            raise typer.Exit(1)
        validate_macos_helper("cad-general")
        print("[green]Swift helper built and validated.[/green]")
        return

    existing = antimicrox_command()
    if existing:
        print(f"[green]AntiMicroX found:[/green] {' '.join(existing)}")
        return

    if no_install:
        print("[yellow]AntiMicroX not found and auto-install is disabled.[/yellow]")
        raise typer.Exit(1)

    installed = install_antimicrox(install_backend)

    if installed:
        print("[green]AntiMicroX installed successfully.[/green]")
    else:
        print("[red]Could not auto-install AntiMicroX.[/red]")
        print("Please install it manually or use a platform-specific backend.")
        raise typer.Exit(1)


@app.command()
def run(
    app_name: str = typer.Argument("cad-general"),
    no_install: bool = typer.Option(
        False,
        "--no-install",
        help="Do not attempt to install AntiMicroX automatically.",
    ),
    install_backend: InstallBackend = typer.Option(
        InstallBackend.auto,
        "--install-backend",
        case_sensitive=False,
        help="Installer backend to use: auto, flatpak, winget, dnf, manual.",
    ),
) -> None:
    system = platform.system().lower()
    _, _ = generate_artifacts(app_name)

    if system == "darwin":
        run_macos_helper(app_name)
        return

    command = antimicrox_command()

    if not command:
        if no_install or not install_antimicrox(install_backend):
            raise typer.Exit(1)
        command = antimicrox_command()

    if not command:
        print("[red]AntiMicroX installed, but executable was not found in PATH.[/red]")
        raise typer.Exit(1)

    profile = ensure_profile(app_name, system)

    run_cmd(
        [
            *command,
            "--hidden",
            "--profile",
            str(profile),
        ]
    )


@app.command()
def doctor() -> None:
    system = platform.system().lower()
    print(f"[bold]Platform:[/bold] {system}")
    print(f"[bold]Python:[/bold] {sys.version.split()[0]}")

    command = antimicrox_command()
    if command:
        print(f"[green]AntiMicroX command:[/green] {' '.join(command)}")
    else:
        print("[yellow]AntiMicroX command not detected.[/yellow]")

    if system == "darwin":
        print(f"[bold]Swift:[/bold] {shutil.which('swift') or 'not found'}")
        print(f"[bold]macOS helper:[/bold] {MACOS_HELPER_DIR}")
    print(f"[bold]Bindings directory:[/bold] {APP_BINDINGS_DIR}")
    print(f"[bold]Profiles directory:[/bold] {PROFILES_DIR}")


if __name__ == "__main__":
    app()
