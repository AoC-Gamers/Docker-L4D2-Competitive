"""Validate a Refined Linux x86 release and compose its game trees in a fresh directory."""
import hashlib
import json
from pathlib import Path
import shutil
import sys


REQUIRED = (
    "addons/metamod.vdf", "addons/metamod/bin/metamod.2.l4d2.so",
    "addons/metamod/sourcemod.vdf", "addons/sourcemod/bin/sourcemod.2.l4d2.so",
    "addons/tickrate_enabler.vdf", "addons/tickrate_enabler.so",
    "addons/metamod/l4dtoolz.vdf", "addons/l4dtoolz/l4dtoolz_mm.so",
    "addons/metamod/stripper.vdf", "addons/stripper/bin/stripper_mm_i486.so",
    "addons/sourcemod/extensions/sourcescramble.ext.so",
    "addons/sourcemod/plugins/optional/fix_pill_pass.smx",
    "addons/sourcemod/translations/spechud.phrases.txt",
    "addons/sourcemod/plugins/left4dhooks.smx", "addons/sourcemod/gamedata/left4dhooks.l4d2.txt",
    "addons/sourcemod/plugins/optional/l4d2_hybrid_scoremod.smx",
    "addons/sourcemod/plugins/optional/readyup.smx", "addons/sourcemod/plugins/match_vote.smx",
    "addons/sourcemod/plugins/fixes/l4d_votepoll_fix.smx", "cfg/generalfixes.cfg",
)
HIBERNATION = "extensions/l4d2_hibernation.ext.2.l4d2.so"


def validate_layer(root, layer, hashes):
    tree = root / layer
    expected = {key for key in hashes if key.startswith(layer + "/")}
    if not expected or tree.is_symlink() or not tree.is_dir():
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


def validate_hibernation(sm):
    # The autoload marker may be empty, but all three files must be in competitive/.
    for name in (HIBERNATION, "extensions/l4d2_hibernation.autoload",
                 "gamedata/l4d2_hibernation.games.txt"):
        path = sm / name
        if not path.is_file() or (path.suffix != ".autoload" and not path.stat().st_size):
            raise ValueError(f"Missing or empty Refined Hibernation Manager file: {name}")
    with (sm / HIBERNATION).open("rb") as stream:
        header = stream.read(20)
    if not header.startswith(b"\x7fELF\x01\x01\x01") or header[16:20] != b"\x03\x00\x03\x00":
        raise ValueError("Refined Hibernation Manager must be an ELF32 x86 shared object")


def prepare(root, stage):
    manifest_file = root / "manifest.json"
    if manifest_file.is_symlink() or not manifest_file.is_file():
        raise ValueError("Missing or invalid Refined manifest")
    manifest = json.loads(manifest_file.read_text())
    if (manifest.get("platform"), manifest.get("architecture")) != ("linux", "x86"):
        raise ValueError("Refined requires the Linux x86 package")
    components = manifest["components"]
    if components.get("l4d2_hibernation", {}).get("type") != "extensions":
        raise ValueError("Refined must include L4D2 Hibernation Manager")
    if int(components["l4d2_hybrid_scoremod"]["version"].split(".")[0]) < 3:
        raise ValueError("Refined requires unified Scoremod+ 3 or newer")

    layers = ("base", "competitive")
    for layer in layers:
        validate_layer(root, layer, manifest["sha256"])
    validate_hibernation(root / "competitive/addons/sourcemod")

    # The installer reconciles the whole SourceMod tree on each publication.
    # Neither templates nor files at the root of the archive belong in the game.
    for layer in layers:
        for folder in ("addons", "cfg", "scripts"):
            source = root / layer / folder
            if source.is_dir():
                shutil.copytree(source, stage / folder, dirs_exist_ok=True)
    for rel in REQUIRED:
        path = stage / rel
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Required Refined file missing or empty: {rel}")


if __name__ == "__main__":
    try:
        prepare(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        sys.exit(f"Invalid Refined release: {exc}")
