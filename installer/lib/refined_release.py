"""Validate a Refined Linux x86 release and compose its game trees in a fresh directory."""
import hashlib
import json
from pathlib import Path
import shutil
import sys


def validate_layer(root, layer, hashes):
    tree = root / layer
    expected = {key for key in hashes if key.startswith(layer + "/")}
    if not any(key.startswith(f"{layer}/addons/") for key in expected):
        raise ValueError(f"Missing Refined addons in {layer}")
    if tree.is_symlink() or not tree.is_dir():
        raise ValueError(f"Invalid Refined layer: {layer}")
    for path in tree.rglob("*"):
        name = path.relative_to(root).as_posix()
        if path.is_symlink():
            raise ValueError(f"Unexpected link in Refined: {name}")
        if path.is_dir():
            continue
        if not path.is_file() or name not in expected:
            raise ValueError(f"Unexpected Refined file: {name}")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != hashes[name]:
                raise ValueError(f"Refined checksum mismatch: {name}")
        expected.remove(name)
    if expected:
        raise ValueError(f"Missing Refined file: {min(expected)}")


def prepare(root, stage):
    manifest_file = root / "manifest.json"
    if manifest_file.is_symlink() or not manifest_file.is_file():
        raise ValueError("Missing or invalid Refined manifest")
    manifest = json.loads(manifest_file.read_text())
    if (manifest.get("platform"), manifest.get("architecture")) != ("linux", "x86"):
        raise ValueError("Refined requires the Linux x86 package")

    layers = ("base", "competitive")
    for layer in layers:
        validate_layer(root, layer, manifest["sha256"])

    # The installer reconciles the whole SourceMod tree on each publication.
    # Neither templates nor files at the root of the archive belong in the game.
    for layer in layers:
        for folder in ("addons", "cfg", "scripts"):
            source = root / layer / folder
            if source.is_dir():
                shutil.copytree(source, stage / folder, dirs_exist_ok=True)


if __name__ == "__main__":
    try:
        prepare(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        sys.exit(f"Invalid Refined release: {exc}")
