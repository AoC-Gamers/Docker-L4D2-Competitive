"""Exercise Refined preparation offline, without a server or network access."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


STACK = Path(__file__).resolve().parents[2] / "stack"
PHRASES = "addons/sourcemod/translations/spechud.phrases.txt"
HIBERNATION = {
    "addons/sourcemod/extensions/l4d2_hibernation.ext.2.l4d2.so":
        b"\x7fELF\x01\x01\x01" + bytes(9) + b"\x03\x00\x03\x00" + bytes(32),
    "addons/sourcemod/extensions/l4d2_hibernation.autoload": b"",
    "addons/sourcemod/gamedata/l4d2_hibernation.games.txt": b"gamedata",
}


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def hashes(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


class RefinedTests(unittest.TestCase):
    def test_release_profiles(self):
        catalog = json.loads((STACK / "manifests/components.json").read_text())
        self.assertNotIn("sir", catalog)
        for profile, tag, suffix in (("default", "latest", "latest"), ("develop", "develop", "dev")):
            data = json.loads((STACK / f"profiles/{profile}.json").read_text())
            self.assertEqual(data["components"], ["refined"])
            src = catalog["refined"] | data["overrides"].get("refined", {})
            self.assertEqual(src["source_type"], "github_release")
            self.assertEqual(src["github_repo"], "AoC-Gamers/L4D2-Competitive-Refined")
            self.assertEqual(src["release_tag"], f"channel/{tag}")
            self.assertEqual(src["asset_name"], f"l4d2cr-linux-{suffix}.zip")
            self.assertTrue(src["hook_required"])
            self.assertFalse(src["prepare_cache"])

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.game = self.root / "candidate"
        self.game.mkdir()
        self.release = self.root / "release"
        self.layer = self.release / "competitive"
        self.env = dict(os.environ, DIR_INSTALLER_LIB=str(STACK.parent / "installer/lib"),
                        DIR_LEFT4DEAD2=str(self.game), DIR_CFG=str(self.game / "cfg"),
                        DIR_SOURCEMOD=str(self.game / "addons/sourcemod"),
                        STACK_PREPARING="true", STACK_ACTIVE_GAME_ROOT=str(self.root / "live"),
                        STACK_EXCLUSION_RECORD=str(self.root / "excluded.log"))
        for path in ("metamod.vdf", "metamod/bin/metamod.2.l4d2.so", "metamod/sourcemod.vdf",
                     "sourcemod/bin/sourcemod.2.l4d2.so", "sourcemod/plugins/antiflood.smx"):
            write(self.release / "base/addons" / path, "base")
        for path in ("tickrate_enabler.so", "l4dtoolz/l4dtoolz_mm.so", "metamod/stripper.vdf",
                     "stripper/bin/stripper_mm_i486.so", "sourcemod/extensions/sourcescramble.ext.so",
                     "sourcemod/plugins/left4dhooks.smx", "sourcemod/gamedata/left4dhooks.l4d2.txt",
                     "sourcemod/plugins/optional/l4d2_hybrid_scoremod.smx",
                     "sourcemod/plugins/optional/readyup.smx", "sourcemod/plugins/match_vote.smx",
                     "sourcemod/plugins/optional/fix_pill_pass.smx",
                     "sourcemod/plugins/fixes/l4d_votepoll_fix.smx"):
            write(self.layer / "addons" / path, "refined")
        for name, contents in HIBERNATION.items():
            (self.layer / name).write_bytes(contents)
        write(self.layer / "addons/sourcemod/extensions/windows.DLL", "windows")
        write(self.layer / PHRASES, "complete")
        write(self.layer / "addons/tickrate_enabler.vdf", '"file" "addons/tickrate_enabler"')
        write(self.layer / "addons/metamod/l4dtoolz.vdf", "addons/l4dtoolz/l4dtoolz_mm")
        write(self.layer / "scripts/test.nut", "script")
        write(self.layer / "cfg/generalfixes.cfg", "sm plugins load fixes/bequiet.smx\nkeep\n")
        write(self.release / "base/cfg/sourcemod/sm_warmode_on.cfg", "sm plugins load basebans.smx\nkeep\n")
        write(self.release / "templates/cfg/autoexec.cfg", "template")
        write(self.layer / "cfg/server.cfg", "excluded default")
        write(self.layer / "cfg/autoexec.cfg", "excluded default")
        write(self.layer / "cfg/confogl_personalize.cfg", "optional")
        write(self.release / "base/cfg/generalfixes.cfg", "overridden")
        self.manifest = dict(platform="linux", architecture="x86", sha256=hashes(self.release),
                             components={"l4d2_hybrid_scoremod": {"version": "3.0.0"},
                                         "l4d2_hibernation": {"type": "extensions"}})

    def prepare(self, action="install", valid=True):
        write(self.release / "manifest.json", json.dumps(self.manifest))
        before = hashes(self.release)
        result = subprocess.run(["bash", STACK / "hooks/refined.default.sh", self.release,
                                 action, "true" if action == "install" else "false", "github_release"],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, valid, result.stderr)
        self.assertEqual(hashes(self.release), before)
        if not valid:
            self.assertEqual(hashes(self.game), {})

    def test_public_install_and_update(self):
        write(self.game / "cfg/autoexec.cfg", "operator")
        self.prepare()
        installed = hashes(self.game)
        self.prepare("update")
        self.assertEqual(hashes(self.game), installed)
        self.assertEqual((self.game / "cfg/autoexec.cfg").read_text(), "operator")
        self.assertNotIn("cfg/server.cfg", installed)
        self.assertNotIn("addons/sourcemod/extensions/windows.DLL", installed)
        log = (self.root / "excluded.log").read_text()
        for name in ("cfg/server.cfg", "addons/sourcemod/extensions/windows.DLL"):
            self.assertEqual(log.count(name + " (removed)"), 2)
        self.assertIn("addons/sourcemod/plugins/antiflood.smx", installed)
        self.assertIn("addons/tickrate_enabler.so", installed)
        self.assertIn("scripts/test.nut", installed)
        self.assertIn("addons/metamod.vdf", installed)
        self.assertNotIn("manifest.json", installed)
        self.assertEqual((self.game / "cfg/generalfixes.cfg").read_text(),
                         (self.layer / "cfg/generalfixes.cfg").read_text())
        for name, data in HIBERNATION.items():
            self.assertEqual((self.game / name).read_bytes(), data)

    def test_existing_manual_cfg_stays_out_of_candidate(self):
        cfg = Path(self.env["STACK_ACTIVE_GAME_ROOT"]) / "cfg/confogl_personalize.cfg"
        write(cfg, "operator")
        self.prepare("update")
        self.assertFalse((self.game / "cfg/confogl_personalize.cfg").exists())
        self.assertEqual(cfg.read_text(), "operator")
        cfg.unlink()
        self.prepare("update")
        self.assertEqual((self.game / "cfg/confogl_personalize.cfg").read_text(), "optional")

    def test_reject_incomplete_hibernation_even_with_matching_checksums(self):
        for name, contents in HIBERNATION.items():
            with self.subTest(missing=name):
                path = self.layer / name
                path.unlink()
                del self.manifest["sha256"]["competitive/" + name]
                self.prepare(valid=False)
                path.write_bytes(contents)
                self.manifest["sha256"]["competitive/" + name] = hashlib.sha256(contents).hexdigest()
        binary = next(name for name in HIBERNATION if name.endswith(".so"))
        wrong = HIBERNATION[binary].replace(b"ELF\x01", b"ELF\x02")
        (self.layer / binary).write_bytes(wrong)
        self.manifest["sha256"]["competitive/" + binary] = hashlib.sha256(wrong).hexdigest()
        self.prepare(valid=False)

    def test_reject_release_before_hibernation(self):
        del self.manifest["components"]["l4d2_hibernation"]
        self.prepare(valid=False)

    def test_reject_missing_layers(self):
        for layer in ("base", "competitive"):
            with self.subTest(layer=layer):
                directory = self.release / layer
                directory.rename(self.root / layer)
                self.prepare(valid=False)
                (self.root / layer).rename(directory)

    def test_reject_incompatible_packages(self):
        self.manifest["platform"] = "win"
        self.prepare(valid=False)
        self.manifest["platform"] = "linux"
        self.manifest["components"]["l4d2_hybrid_scoremod"]["version"] = "2.1"
        self.prepare(valid=False)

    def test_reject_modified_extra_missing_and_linked_files(self):
        path = self.layer / PHRASES
        path.write_text("corrupt")
        self.prepare(valid=False)
        path.unlink()
        self.prepare(valid=False)
        path.symlink_to(self.layer / "scripts/test.nut")
        self.prepare(valid=False)
        path.unlink()
        write(path, "complete")
        write(self.layer / "addons/extra.so", "unexpected")
        self.prepare(valid=False)

    def test_reject_incomplete_manifest_and_active_destination(self):
        self.env["STACK_ACTIVE_GAME_ROOT"] = str(self.game)
        self.prepare(valid=False)
        self.env["STACK_ACTIVE_GAME_ROOT"] = str(self.root / "live")
        (self.layer / PHRASES).unlink()
        del self.manifest["sha256"]["competitive/" + PHRASES]
        self.prepare(valid=False)


if __name__ == "__main__":
    unittest.main()
