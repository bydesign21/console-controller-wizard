# Controller Mapping Studio

Cross-platform controller-to-desktop mapping studio with CAD-friendly starter profiles.

Current backend strategy:

- Windows: AntiMicroX via `winget`
- Linux: AntiMicroX via `flatpak`, with `dnf` fallback
- macOS: native Swift helper using `GameController` and Quartz event APIs

## Quick start

```bash
uv sync
uv run autodesk-controller
uv run autodesk-controller setup
uv run autodesk-controller generate cad-general
uv run autodesk-controller run cad-general
```

## Notes

- Source binding configs live in `bindings/apps/`.
- Generated AntiMicroX and macOS runtime artifacts live in `profiles/`.
- The macOS helper requires Accessibility permission.
- Running `uv run autodesk-controller` opens the profile editor directly.
- The editor lets you create, duplicate, save, and regenerate outputs from one desktop UI.
- Starter profiles are included for `cad-general`, `autocad`, `fusion360`, `inventor`, and `navisworks`.
