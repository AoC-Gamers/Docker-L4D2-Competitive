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
        write(self.release / "base/addons/sourcemod/plugins/antiflood.smx", "base")
        write(self.layer / "addons/example/runtime/custom.so", "refined")
        write(self.layer / "addons/example.vdf", '"file" "addons/example/runtime/custom"')
        write(self.layer / "addons/sourcemod/extensions/windows.DLL", "windows")
        write(self.layer / PHRASES, "complete")
        write(self.layer / "scripts/test.nut", "script")
        write(self.layer / "cfg/generalfixes.cfg", "sm plugins load fixes/bequiet.smx\nkeep\n")
        write(self.release / "base/cfg/sourcemod/sm_warmode_on.cfg", "sm plugins load basebans.smx\nkeep\n")
        write(self.release / "templates/cfg/autoexec.cfg", "template")
        write(self.layer / "cfg/server.cfg", "excluded default")
        write(self.layer / "cfg/autoexec.cfg", "excluded default")
        write(self.layer / "cfg/confogl_personalize.cfg", "optional")
        write(self.release / "base/cfg/generalfixes.cfg", "overridden")
        self.manifest = dict(platform="linux", architecture="x86", sha256=hashes(self.release))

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
        for name in ("addons/example/runtime/custom.so", "addons/example.vdf"):
            self.assertEqual(installed[name], self.manifest["sha256"]["competitive/" + name])
        self.assertIn("scripts/test.nut", installed)
        self.assertNotIn("manifest.json", installed)
        self.assertEqual((self.game / "cfg/generalfixes.cfg").read_text(),
                         (self.layer / "cfg/generalfixes.cfg").read_text())

    def test_existing_manual_cfg_stays_out_of_candidate(self):
        cfg = Path(self.env["STACK_ACTIVE_GAME_ROOT"]) / "cfg/confogl_personalize.cfg"
        write(cfg, "operator")
        self.prepare("update")
        self.assertFalse((self.game / "cfg/confogl_personalize.cfg").exists())
        self.assertEqual(cfg.read_text(), "operator")
        cfg.unlink()
        self.prepare("update")
        self.assertEqual((self.game / "cfg/confogl_personalize.cfg").read_text(), "optional")

    def test_component_catalog_is_ignored(self):
        self.manifest["components"] = {"future_plugin": {"version": "custom"}}
        self.prepare()
        installed = hashes(self.game)
        self.manifest["components"] = {}
        self.prepare("update")
        self.assertEqual(hashes(self.game), installed)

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
        self.manifest["architecture"] = "x86_64"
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

    def test_reject_layer_without_addons_and_active_destination(self):
        self.env["STACK_ACTIVE_GAME_ROOT"] = str(self.game)
        self.prepare(valid=False)
        self.env["STACK_ACTIVE_GAME_ROOT"] = str(self.root / "live")
        (self.layer / "addons").rename(self.root / "addons")
        self.manifest["sha256"] = hashes(self.release)
        self.prepare(valid=False)


if __name__ == "__main__":
    unittest.main()
