"""Filesystem contracts for the installer helpers."""
import io
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'installer/lib'))
import git_original
import safe_extract


class InstallerFilesystem(unittest.TestCase):
    def test_archive_validation_precedes_extraction(self):
        for name in ('../escape', '/absolute', 'dir\\file'):
            with self.assertRaises(ValueError):
                safe_extract.check(name)
        safe_extract.check('./')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root/'safe.zip'
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr('dir/file', 'content')
            dest = root/'output'
            safe_extract.extract(archive, dest, True)
            self.assertFalse(dest.exists())
            safe_extract.extract(archive, dest)
            self.assertEqual((dest/'dir/file').read_text(), 'content')
            with zipfile.ZipFile(archive, 'w') as z:
                link = zipfile.ZipInfo('link')
                link.external_attr = (stat.S_IFLNK | 0o777) << 16
                z.writestr(link, 'outside')
            with self.assertRaises(ValueError):
                safe_extract.extract(archive, dest)
            archive = root/'safe.tar'
            with tarfile.open(archive, 'w') as tar:
                item = tarfile.TarInfo('file')
                item.size = 3
                tar.addfile(item, io.BytesIO(b'abc'))
            safe_extract.extract(archive, dest, True)
            subprocess.run([sys.executable, str(ROOT/'installer/lib/safe_extract.py'), str(archive), str(dest)], check=True)
            self.assertEqual((dest/'file').read_bytes(), b'abc')
            with tarfile.open(archive, 'w') as tar:
                item = tarfile.TarInfo('link')
                item.type = tarfile.SYMTYPE
                item.linkname = '../outside'
                tar.addfile(item)
            with self.assertRaises(ValueError):
                safe_extract.extract(archive, dest)

    def test_git_mode_repair_rejects_content_changes_and_untracked_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            script = root/'script'
            script.write_text('echo fixture\n')
            script.chmod(0o755)
            (root/'text').write_text('text')
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture'], cwd=root, check=True)
            script.chmod(0o644)
            (root/'text').chmod(0o755)
            subprocess.run([sys.executable, str(ROOT/'installer/lib/git_original.py'), str(root)], check=True)
            self.assertTrue(script.stat().st_mode & 0o100)
            self.assertFalse((root/'text').stat().st_mode & 0o100)
            script.write_text('modified\n')
            self.assertFalse(git_original.restore_modes(root))
            subprocess.run(['git', 'checkout', '--', 'script'], cwd=root, check=True)
            (root/'untracked').write_text('private')
            self.assertFalse(git_original.restore_modes(root))
