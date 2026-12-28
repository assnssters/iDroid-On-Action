# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline workflow checks. Run on Linux with Python 3, PyYAML and Bash."""

import hashlib
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github/workflows/idroid.yml'
SYSTEMS = {'iOS': 'iPhone14,7', 'iPadOS': 'iPad14,1', 'macOS': 'MacBookAir10,1',
           'watchOS': 'Watch7,1', 'tvOS': 'AppleTV14,1', 'HomeView': 'HomeAccessory17,1'}


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflow = yaml.safe_load(WORKFLOW.read_text())
        # PyYAML accepts YAML 1.1, where an unquoted 'on' parses as True.
        cls.events = workflow.get('on', workflow.get(True))
        cls.inputs = cls.events['workflow_dispatch']['inputs']
        cls.concurrency = workflow['concurrency']
        cls.job = workflow['jobs']['idroid']
        prepare, start, _, _ = [step['run'] for step in cls.job['steps'] if 'run' in step]
        # Stop before starting downloads or following logs. The shell sees only
        # builtins and the stub below; no Docker daemon, network or guest needed.
        cls.select = prepare[:prepare.index('pids=()')]
        cls.start = start[:start.index('exec {log_fd}')]

    def test_defaults(self):
        self.assertEqual(list(self.events), ['workflow_dispatch'])
        self.assertEqual(self.concurrency, {'group': 'idroid', 'cancel-in-progress': False})
        self.assertEqual(self.job['runs-on'], 'ubuntu-24.04-arm')
        self.assertEqual(self.inputs['system']['options'], list(SYSTEMS))
        self.assertEqual(self.inputs['system']['default'], 'iOS')
        self.assertEqual(self.inputs['width']['options'], ['400', '540', '720', '1080', '1280'])
        self.assertEqual(self.inputs['width']['default'], '540')
        for flag in ('sileo', 'tweaks'):
            self.assertEqual(self.inputs[flag]['type'], 'boolean')
            self.assertIs(self.inputs[flag]['default'], False)

    def test_vendor_checksums(self):
        notes = (ROOT / 'vendor/README.md').read_text()
        for name, source, binaries in [
            ('idroid-dns-arm64e', WORKFLOW, ['idroid-dns', 'idroid-dns-mac']),
            ('linux-arm64', ROOT / 'scripts/prepare-graphics.sh',
             ['gpu-host', 'libreims_vgpu.so', 'reims-vgpu-compile']),
        ]:
            path = f'vendor/{name}.tar.gz'
            sha = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
            self.assertIn(f'{sha}  {path}', source.read_text())
            with tarfile.open(ROOT / path) as archive:
                for binary in binaries:
                    entry = archive.getmember(f'{name}/{binary}' if name == 'idroid-dns-arm64e' else binary)
                    self.assertTrue(entry.isfile())
                    if not binary.endswith('.so'):
                        self.assertTrue(entry.mode & 0o100)
                    with archive.extractfile(entry) as stream:
                        digest = hashlib.sha256(stream.read()).hexdigest()
                    self.assertIn(f'`{binary}` | `{digest}`', notes)

    def launch(self, system, sileo, tweaks, width='540'):
        script = '''
        docker() { printf '%s\\n' "$@" >> "$RUNNER_TEMP/argv"; }
        GPU_PID=$$
        ''' + self.select + '\nsource "$GITHUB_ENV"\nprintf "%s" "$dns" > "$RUNNER_TEMP/dns"\n' + self.start
        with tempfile.TemporaryDirectory() as tmp:
            flags = {'REQUESTED_SILEO': sileo, 'SILEO': system == 'iOS' and sileo, 'TWEAKS': tweaks}
            env = {key: str(value).lower() for key, value in flags.items()}
            env.update(PATH=tmp, SYSTEM=system, STREAM_WIDTH=width, IMAGE='test-image',
                       RUNNER_TEMP=tmp, GITHUB_ENV=tmp + '/env')
            result = subprocess.run(['/bin/bash', '-eu', '-c', script], env=env, cwd=tmp,
                                    text=True, stdout=subprocess.PIPE, timeout=5, check=True)
            args = (Path(tmp) / 'argv').read_text().splitlines()
            dns = {'watchOS': '', 'macOS': 'idroid-dns-mac'}.get(system, 'idroid-dns')
            self.assertEqual((Path(tmp) / 'dns').read_text(), dns)
            self.assertEqual(args.count('run'), 1)
            self.assertEqual(args[-1], 'test-image')
            for arg in ['-dit', 'linux/arm64', '127.0.0.1:8080:8080', 'IDROID_WEB_WIDTH=' + width,
                        'IDROID_DEVICE=' + SYSTEMS[system]]:
                self.assertIn(arg, args)
            panel = Path(tmp) / 'mac-panel'
            if system == 'macOS':
                self.assertEqual(panel.read_text().strip(), '1280x800@144')
                self.assertIn(f'{panel}:/data/mac-panel:ro', args)
            else:
                self.assertFalse(panel.exists())
            return '\n'.join(args), result.stdout

    def test_stream_width_preserves_mac_desktop_size(self):
        for width in self.inputs['width']['options']:
            with self.subTest(width=width):
                cmd, _ = self.launch('macOS', False, False, width)
                self.assertIn('--panel 1280x800@144 --touch-rotate 0', cmd)

    def test_device_mounts_and_controls(self):
        for system in SYSTEMS:
            with self.subTest(system=system):
                cmd, _ = self.launch(system, False, False)
                self.assertEqual('idroid-dns:ro' in cmd, system != 'watchOS')
                self.assertIn('fetch-firmware.py:/opt/idroid/docker/fetch-firmware.py:ro', cmd)
                for part in ('idroid-installd:ro', 'Install.app:ro', 'guest-share.py:ro', 'ipa-preflight.py:ro'):
                    self.assertEqual(part in cmd, system == 'iOS')
                for part in ('--gpu /run/idroid/device', '/run/idroid:ro', 'reims-graphics.bundle:ro', 'IDROID_REFRESH=30'):
                    self.assertEqual(part in cmd, system not in ('iOS', 'iPadOS'))
                self.assertEqual('CA_DISABLE_ASYNCHRONOUS=1' in cmd, system in ('iOS', 'iPadOS'))
                self.assertEqual('--panel 1280x800@144 --touch-rotate 0' in cmd, system == 'macOS')

    def test_optional_packages(self):
        for system in SYSTEMS:
            for sileo, tweaks in [(False, True), (True, False), (True, True)]:
                with self.subTest(system=system, sileo=sileo, tweaks=tweaks):
                    cmd, logs = self.launch(system, sileo, tweaks)
                    enabled = system == 'iOS' and sileo
                    self.assertEqual('::warning::' in logs, not enabled)
                    self.assertEqual('--sileo' in cmd, enabled)
                    self.assertEqual('IDROID_PACKAGE_ROOT=' in cmd, enabled)
                    self.assertEqual('--tweaks' in cmd, enabled and tweaks)
                    self.assertEqual('Install.app:ro' in cmd, system == 'iOS')
                    self.assertEqual(cmd.count('IDROID_ARGS='), 1)
                    self.assertEqual('idroid-installd:ro' in cmd, system == 'iOS' and not sileo)
                    self.assertEqual('CA_DISABLE_ASYNCHRONOUS=1' in cmd, system in ('iOS', 'iPadOS'))
