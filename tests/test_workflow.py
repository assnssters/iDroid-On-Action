# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline workflow checks. Run on Linux with Python 3, PyYAML and Bash."""

import hashlib
from itertools import product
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
REQUIRED_BUNDLES = {'macOS': 'gpu-mac', 'watchOS': 'gpu-watch', 'tvOS': 'gpu-watch', 'HomeView': 'gpu-watch'}


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflow = yaml.safe_load(WORKFLOW.read_text())
        # PyYAML accepts YAML 1.1, where an unquoted 'on' parses as True.
        cls.events = workflow.get('on', workflow.get(True))
        cls.inputs = cls.events['workflow_dispatch']['inputs']
        cls.concurrency = workflow['concurrency']
        cls.job = workflow['jobs']['idroid']
        prepare, start, cls.live, _ = [step['run'] for step in cls.job['steps'] if 'run' in step]
        # Stub Docker and the preparation scripts, stopping before disk cleanup
        # and downloads. The shell sees only builtins and our stubs.
        cls.select = prepare[:prepare.index('if (( $(df -B1')]
        cls.start = start[:start.index('exec {log_fd}')]

    def test_defaults(self):
        self.assertEqual(list(self.events), ['workflow_dispatch'])
        self.assertEqual(self.concurrency, {'group': 'idroid', 'cancel-in-progress': False})
        self.assertEqual(self.job['runs-on'], 'ubuntu-24.04-arm')
        self.assertEqual(self.inputs['system']['options'], list(SYSTEMS))
        self.assertEqual(self.inputs['system']['default'], 'iOS')
        self.assertEqual(self.inputs['width']['options'], ['400', '540', '720', '1080', '1280'])
        self.assertEqual(self.inputs['width']['default'], '540')
        resolution = self.inputs['ios_resolution']
        self.assertEqual(resolution['type'], 'choice')
        self.assertEqual(resolution['default'], '1170x2532@3')
        self.assertEqual(resolution['options'], ['1170x2532@3', '780x1688@2', '720x1560@2', '640x1384@2'])
        self.assertEqual(self.job['steps'][2]['env']['IOS_RESOLUTION'], '${{ inputs.ios_resolution }}')
        for flag in ('vgpu', 'sileo', 'tweaks'):
            self.assertEqual(self.inputs[flag]['type'], 'boolean')
            self.assertIs(self.inputs[flag]['default'], False)
        self.assertEqual(self.job['steps'][1]['env']['REQUESTED_VGPU'], '${{ inputs.vgpu }}')

    def test_vendor_checksums(self):
        notes = (ROOT / 'vendor/README.md').read_text()
        for name, source, binaries in [
            ('idroid-dns-arm64e', WORKFLOW, ['idroid-dns', 'idroid-dns-mac']),
            ('linux-arm64', ROOT / 'scripts/stage-graphics.sh',
             ['gpu-host', 'libreims_vgpu.so', 'reims-vgpu-compile']),
            ('idroid-share-kernels', ROOT / 'scripts/prepare-kernel.sh', ['ikernel']),
            ('fwprep-sileo-arm64', ROOT / 'scripts/prepare-sileo.sh', ['fwprep-sileo']),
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

    def test_compose_and_actions_use_the_same_release_and_full_vgpu_flags(self):
        compose = yaml.safe_load((ROOT / 'compose.yml').read_text())['services']['idroid']
        image = self.job['env']['IMAGE']
        self.assertRegex(image, r'^ghcr.io/tiann/idroid@sha256:[0-9a-f]{64}$')
        self.assertEqual(compose['image'], image)
        self.assertIn(f'FROM {image} AS prepare', (ROOT / 'docker/compose.Dockerfile').read_text())
        ref = self.job['env']['IDROID_REF']
        self.assertRegex(ref, r'^[0-9a-f]{40}$')
        self.assertIn(f'IDROID_REF={ref}', (ROOT / 'docker/compose-prepare.sh').read_text())
        options = compose['environment']['IDROID_ARGS'].split()
        self.assertEqual(options.pop(), '${IDROID_EXTRA_ARGS:-}')
        cmd, _ = self.launch('iOS', True, True, vgpu=True)
        self.assertIn('IDROID_ARGS=' + ' '.join(options), cmd.splitlines())
        self.assertNotIn('backboardd', options)
        self.assertEqual(compose['environment']['IDROID_REFRESH'], '30')

    def test_live_logs_ignore_failed_tunnels_but_monitor_guest_and_gpu(self):
        stubs = '''
        docker() {
            if [[ "$CASE" == lost_container ]]; then exec /bin/sleep .05; fi
            exec /bin/sleep 2
        }
        tail() {
            if [[ "${@: -1}" == */gpu.log ]]; then
                if [[ "$CASE" == lost_gpu ]]; then exec /bin/sleep .05; fi
                exec /bin/sleep 2
            fi
            return 1  # A failed tunnel follower must not end the guest session.
        }
        python3() { :; }
        sleep() { exec /bin/sleep .2; }
        '''
        for case, gpu, expected in [('ok', '', 0), ('ok', '1', 0),
                                    ('lost_container', '', 1), ('lost_gpu', '1', 1)]:
            with self.subTest(case=case, gpu=gpu), tempfile.TemporaryDirectory() as tmp:
                env = dict(PATH='/usr/bin:/bin', RUNNER_TEMP=tmp, MINUTES='1', CASE=case,
                           SINCE='2026-01-01T00:00:00Z', TUNNELS_PID='1', GPU_PID=gpu,
                           GITHUB_STEP_SUMMARY=tmp + '/summary')
                result = subprocess.run(['/bin/bash', '-euo', 'pipefail', '-c', stubs + self.live],
                                        env=env, text=True, capture_output=True, timeout=3)
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def launch(self, system, sileo, tweaks, width='540', *, vgpu=False, resolution=None):
        script = '''
        docker() {
            if [[ "$1" != pull ]]; then printf '%s\\n' "$@" >> "$RUNNER_TEMP/argv"; fi
        }
        bash() {
            printf '%s\\n' "$*" >> "$RUNNER_TEMP/scripts"
            if [[ "$1" == scripts/prepare-graphics.sh ]]; then echo "GPU_PID=$$" >> "$GITHUB_ENV"; fi
        }
        ''' + self.select + '''
        for pid in "${pids[@]}"; do wait "$pid"; done
        source "$GITHUB_ENV"
        printf "%s" "$dns" > "$RUNNER_TEMP/dns"
        ''' + self.start
        with tempfile.TemporaryDirectory() as tmp:
            flags = {'REQUESTED_VGPU': vgpu, 'REQUESTED_SILEO': sileo,
                     'SILEO': system == 'iOS' and sileo, 'TWEAKS': tweaks}
            env = {key: str(value).lower() for key, value in flags.items()}
            env.update(PATH=tmp, SYSTEM=system, STREAM_WIDTH=width, IMAGE='test-image',
                       IOS_RESOLUTION=resolution or self.inputs['ios_resolution']['default'],
                       RUNNER_TEMP=tmp, GITHUB_ENV=tmp + '/env')
            result = subprocess.run(['/bin/bash', '-eu', '-c', script], env=env, cwd=tmp,
                                    text=True, stdout=subprocess.PIPE, timeout=5, check=True)
            args = (Path(tmp) / 'argv').read_text().splitlines()
            bundle = REQUIRED_BUNDLES.get(system, 'gpu' if vgpu else '')
            scripts = Path(tmp) / 'scripts'
            expected = ['scripts/prepare-ios.sh'] if system == 'iOS' else []
            if bundle:
                expected.append('scripts/prepare-graphics.sh ' + bundle)
            self.assertCountEqual(scripts.read_text().splitlines() if scripts.exists() else [], expected)
            self.assertIn('Graphics: vGPU' if bundle else 'Graphics: CPU rendering', result.stdout)
            dns = {'watchOS': '', 'macOS': 'idroid-dns-mac'}.get(system, 'idroid-dns')
            self.assertEqual((Path(tmp) / 'dns').read_text(), dns)
            self.assertEqual(args.count('run'), 1)
            # Graphics and package flags must reach ikernel in one environment value.
            options = [arg.split('=', 1)[1] for arg in args if arg.startswith('IDROID_ARGS=')]
            self.assertEqual(len(options), 1)
            guest_args = options[0].split()
            if bundle:
                self.assertEqual(guest_args[:2], ['--gpu', '/run/idroid/device'])
            else:
                self.assertNotIn('--gpu', guest_args)
            self.assertEqual('CA_DISABLE_ASYNCHRONOUS=1' in guest_args, not bundle)
            enabled = system == 'iOS' and sileo
            self.assertNotIn('--sileo', guest_args)
            self.assertEqual('--packages' in guest_args, enabled)
            self.assertEqual('--tweaks' in guest_args, enabled and tweaks)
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

    def test_ios_render_resolution_is_independent_of_stream_width_and_graphics(self):
        for mode, vgpu in product(self.inputs['ios_resolution']['options'], (False, True)):
            with self.subTest(mode=mode, vgpu=vgpu):
                cmd, _ = self.launch('iOS', True, True, '400', vgpu=vgpu, resolution=mode)
                args = next(line for line in cmd.splitlines() if line.startswith('IDROID_ARGS=')).split()
                if mode == '1170x2532@3':
                    self.assertNotIn('--phone-display', args)
                else:
                    self.assertEqual(args.count('--phone-display'), 1)
                    self.assertEqual(args[args.index('--phone-display') + 1], mode)
                self.assertNotIn('backboardd', args)
        for system in SYSTEMS.keys() - {'iOS'}:
            with self.subTest(system=system):
                cmd, _ = self.launch(system, False, False, vgpu=True, resolution='780x1688@2')
                self.assertNotIn('--phone-display', cmd)

    def test_stream_width_preserves_mac_desktop_size(self):
        for width in self.inputs['width']['options']:
            with self.subTest(width=width):
                cmd, _ = self.launch('macOS', False, False, width)
                self.assertIn('--panel 1280x800@144 --touch-rotate 0', cmd)

    def test_device_mounts_and_controls(self):
        for system, vgpu in product(SYSTEMS, (False, True)):
            with self.subTest(system=system, vgpu=vgpu):
                cmd, _ = self.launch(system, False, False, vgpu=vgpu)
                gpu = system in REQUIRED_BUNDLES or vgpu
                self.assertEqual('idroid-dns:ro' in cmd, system != 'watchOS')
                self.assertIn('fetch-firmware.py:/opt/idroid/docker/fetch-firmware.py:ro', cmd)
                for part in ('idroid-installd:ro', 'Install.app:ro', 'guest-share.py:ro', 'ipa-preflight.py:ro',
                             'ios/ikernel:/usr/local/bin/ikernel:ro'):
                    self.assertEqual(part in cmd, system == 'iOS')
                for part in ('/run/idroid:ro', 'reims-graphics.bundle:ro',
                             'IDROID_REFRESH=30', '--gpu-not cameracaptured', 'RB_DISABLE_GPU=1'):
                    self.assertEqual(part in cmd, gpu)
                for flag in ('CA_DISABLE_PRECOMPILED_PIPELINES=1', 'CA_DISABLE_COMPRESSED_CG_IMAGES=1'):
                    self.assertEqual(flag in cmd, gpu and system != 'macOS')
                self.assertEqual('CA_VIBRANT_CLAMP_LIMIT=1' in cmd, vgpu and system in ('iOS', 'iPadOS'))
                self.assertEqual('--panel 1280x800@144 --touch-rotate 0' in cmd, system == 'macOS')

    def test_optional_packages(self):
        for system, vgpu in product(SYSTEMS, (False, True)):
            for sileo, tweaks in [(False, True), (True, False), (True, True)]:
                with self.subTest(system=system, vgpu=vgpu, sileo=sileo, tweaks=tweaks):
                    cmd, logs = self.launch(system, sileo, tweaks, vgpu=vgpu)
                    enabled = system == 'iOS' and sileo
                    self.assertEqual('::warning::' in logs, not enabled)
                    self.assertEqual('IDROID_PACKAGE_ROOT=' in cmd, enabled)
                    self.assertEqual('Install.app:ro' in cmd, system == 'iOS')
                    self.assertEqual('idroid-installd:ro' in cmd, system == 'iOS' and not sileo)
