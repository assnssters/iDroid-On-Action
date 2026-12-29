# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline extraction of the matching prebuilt iOS compatibility kernel."""

import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/prepare-kernel.sh'


class KernelPreparation(unittest.TestCase):
    def test_checksums_and_scoped_patches_are_shipped_with_complete_sources(self):
        notes = (ROOT / 'vendor/README.md').read_text()
        with tarfile.open(ROOT / 'vendor/idroid-share-kernels.tar.gz') as archive:
            checksums = dict(line.split()[::-1] for line in archive.extractfile('SHA256SUMS').read().decode().splitlines())
            self.assertEqual(set(checksums), {'ikernel-standard', 'ikernel-sileo'})
            for variant in ('standard', 'sileo'):
                with self.subTest(variant=variant):
                    name = 'ikernel-' + variant
                    digest = hashlib.sha256(archive.extractfile(name).read()).hexdigest()
                    self.assertEqual(digest, checksums[name])
                    self.assertIn(f'`{name}` | `{digest}`', notes)
                    patch = archive.extractfile(f'source/{variant}.patch').read().decode()
                    paths = {line.split()[2] for line in patch.splitlines() if line.startswith('diff --git ')}
                    self.assertEqual(paths, {'a/kernel/bsd.cpp', 'a/kernel/proc.cpp', 'a/kernel/proc.h'})

    def test_both_image_variants_are_static_arm64_and_match_their_sources(self):
        with tarfile.open(ROOT / 'vendor/idroid-share-kernels.tar.gz') as archive:
            for sileo, variant in [(None, 'standard'), ('false', 'standard'), ('true', 'sileo')]:
                with self.subTest(sileo=sileo), tempfile.TemporaryDirectory() as tmp:
                    env = dict(os.environ, RUNNER_TEMP=tmp)
                    env.pop('SILEO', None)
                    if sileo is not None:
                        env['SILEO'] = sileo
                    subprocess.run(['bash', str(SCRIPT)], env=env, cwd=tmp, check=True, timeout=10)
                    binary = Path(tmp) / 'ios/ikernel'
                    self.assertEqual(binary.read_bytes(), archive.extractfile('ikernel-' + variant).read())
                    self.assertTrue(os.access(binary, os.X_OK))
                    elf = binary.read_bytes()
                    self.assertEqual(elf[:6], b'\x7fELF\x02\x01')
                    self.assertEqual(struct.unpack_from('<H', elf, 18)[0], 183)  # EM_AARCH64
                    phoff, = struct.unpack_from('<Q', elf, 32)
                    phsize, phcount = struct.unpack_from('<HH', elf, 54)
                    kinds = [struct.unpack_from('<I', elf, phoff + i * phsize)[0] for i in range(phcount)]
                    self.assertNotIn(3, kinds)  # PT_INTERP would require a host dynamic linker.
                    source = archive.extractfile(f'source/{variant}/kernel/proc.cpp').read()
                    self.assertIn(b'!strcmp(p->path, "/usr/libexec/pkd")', source)
                    for name in ('CMakeLists.txt', 'LICENSE', 'guest/installer/adhoc_sign.h'):
                        self.assertTrue(archive.getmember(f'source/{variant}/{name}').isfile())

    def test_unknown_variant_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(['bash', str(SCRIPT)], env=dict(os.environ, RUNNER_TEMP=tmp, SILEO='other'),
                                    text=True, capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Invalid SILEO value', result.stderr)
            self.assertFalse((Path(tmp) / 'ios/ikernel').exists())

    def test_query_compatibility_never_changes_internal_vault_checks(self):
        with tarfile.open(ROOT / 'vendor/idroid-share-kernels.tar.gz') as archive:
            for variant in ('standard', 'sileo'):
                with self.subTest(variant=variant):
                    prefix = f'source/{variant}/'
                    source = archive.extractfile(prefix + 'kernel/proc.cpp').read()
                    self.assertIn(b'if (profile_query && p && identity::phone())', source)
                    self.assertIn(b'if (pid == self().pid && !strcmp(p->path, "/usr/libexec/pkd"))', source)
                    header = archive.extractfile(prefix + 'kernel/proc.h').read()
                    self.assertIn(b'bool sandboxed(int32_t pid, bool profile_query = false);', header)
                    bsd = archive.extractfile(prefix + 'kernel/bsd.cpp').read()
                    self.assertIn(b'proc::sandboxed(target_pid, true)', bsd)
                    sandbox = archive.extractfile(prefix + 'kernel/sandbox.cpp').read()
                    self.assertIn(b'proc::sandboxed(proc::self_pid()) && profile_vault(host_path, fd)', sandbox)
                    self.assertTrue(archive.getmember(prefix + 'tests/host/test_launchservices_profile.py').isfile())
                    self.assertTrue(archive.getmember(prefix + 'docs/share-launchservices.md').isfile())

    def test_corrupt_archive_is_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'scripts').mkdir()
            (root / 'vendor').mkdir()
            script = root / 'scripts/prepare-kernel.sh'
            shutil.copyfile(SCRIPT, script)
            (root / 'vendor/idroid-share-kernels.tar.gz').write_bytes(b'not a verified build')
            result = subprocess.run(['bash', str(script)], env=dict(os.environ, RUNNER_TEMP=tmp, SILEO='false'),
                                    text=True, capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / 'ios/ikernel').exists())

    def test_ios_preparation_checks_kernel_before_downloading_components(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / 'scripts'
            scripts.mkdir()
            (root / 'vendor').mkdir()
            for name in ('prepare-ios.sh', 'prepare-kernel.sh'):
                shutil.copyfile(ROOT / 'scripts' / name, scripts / name)
            (root / 'vendor/idroid-share-kernels.tar.gz').write_bytes(b'not a verified build')
            marker = root / 'download-started'
            (scripts / 'download.sh').write_text('touch "$RUNNER_TEMP/download-started"\n')
            result = subprocess.run(['bash', str(scripts / 'prepare-ios.sh')],
                                    env=dict(os.environ, RUNNER_TEMP=tmp, SILEO='true'),
                                    text=True, capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('FAILED', result.stdout + result.stderr)
            self.assertFalse(marker.exists())
            self.assertFalse((root / 'ios/ikernel').exists())


if __name__ == '__main__':
    unittest.main()
