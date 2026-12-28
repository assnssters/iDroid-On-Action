# SPDX-License-Identifier: GPL-3.0-or-later
"""No external services or guest networking are used by these checks."""

from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('tunnels', ROOT / 'scripts/tunnels.py')
tunnels = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tunnels)
URLS = {'cloudflare': 'https://example-guest.z1.trycloudflare.com',
        'localhost': 'https://example-guest.lhr.life',
        'pinggy': 'https://example-guest.run.pinggy-free.link'}


class TunnelFunctions(unittest.TestCase):
    def test_only_provider_urls(self):
        for key, url in URLS.items():
            with self.subTest(key=key):
                text = f'\x1b[32m| {url} |\x1b[0m\n'
                self.assertEqual(tunnels.find_urls(key, text), [url])
                self.assertEqual(tunnels.find_urls(key, url + '.attacker.example'), [])
        self.assertEqual(tunnels.find_urls('localhost', 'https://admin.localhost.run '
                                          'https://localhost.run/docs/'), [])
        self.assertEqual(tunnels.find_urls('localhost', 'https://free-name.localhost.run/'),
                         ['https://free-name.localhost.run'])

    def test_commands_offer_no_credentials_and_only_forward_viewer(self):
        directory = Path('/runner/tunnels')
        commands = tunnels.commands(directory, 'http://127.0.0.1:8080')
        self.assertEqual(list(commands), list(URLS))
        self.assertEqual(commands['cloudflare'], ['/runner/cloudflared', 'tunnel', '--no-autoupdate',
                                                 '--protocol', 'http2', '--url', 'http://127.0.0.1:8080'])
        for key, forward, host in [('localhost', '80:127.0.0.1:8080', 'nokey@localhost.run'),
                                   ('pinggy', '0:127.0.0.1:8080', 'free@free.pinggy.io')]:
            command = commands[key]
            for option in ('BatchMode=yes', 'IdentityFile=none', 'IdentityAgent=none', 'IdentitiesOnly=yes',
                           'StrictHostKeyChecking=accept-new', 'ExitOnForwardFailure=yes',
                           'UserKnownHostsFile=/runner/tunnels/known_hosts'):
                self.assertIn(option, command)
            self.assertEqual(command[:4], ['ssh', '-F', '/dev/null', '-T'])
            self.assertEqual(command[-3:], ['-R', forward, host])
        for origin in ('http://0.0.0.0:8080', 'http://127.0.0.1:22', 'https://example.org:8080'):
            with self.assertRaises(ValueError):
                tunnels.commands(directory, origin)

    def test_readiness_accepts_booting_viewer_not_provider_html(self):
        class Response(io.BytesIO):
            status = 200

        for body, code, expected in [(b'{"connected":false,"power":false,"frames":0}', 200, True),
                                     (b'<html>Confirm your visit</html>', 200, False),
                                     (b'{"message":"tunnel ready"}', 200, False),
                                     (b'[]', 200, False),
                                     (b'{"connected":true,"power":true,"frames":1}', 502, False)]:
            with self.subTest(body=body, code=code):
                response = Response(body)
                response.status = code
                with patch.object(tunnels, 'urlopen', return_value=response) as fetch:
                    self.assertEqual(tunnels.probe_viewer(URLS['cloudflare']), expected)
                    request = fetch.call_args.args[0]
                    self.assertEqual(request.full_url, URLS['cloudflare'] + '/api/status')
                    self.assertEqual(fetch.call_args.kwargs, {'timeout': 5})
        with patch.object(tunnels, 'urlopen', side_effect=OSError('DNS not ready')):
            self.assertFalse(tunnels.probe_viewer(URLS['cloudflare']))

    def test_state_wait_and_summary(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.assertEqual(tunnels.read_state(directory), {})
            state = {key: {'name': name, 'url': URLS[key], 'status': 'pending'}
                     for key, (name, _) in tunnels.PROVIDERS.items()}
            state['pinggy']['status'] = 'ready'
            tunnels.save_state(directory, state)
            self.assertEqual(tunnels.read_state(directory), state)
            self.assertEqual(tunnels.wait_for_url(directory, 0.1, os.getpid()), URLS['pinggy'])
            with redirect_stdout(io.StringIO()) as output:
                tunnels.summary(directory)
            self.assertIn(f'[Open viewer]({URLS["pinggy"]})', output.getvalue())
            self.assertNotIn(URLS['cloudflare'], output.getvalue())
            self.assertIn('60 minutes', output.getvalue())
            state['pinggy']['status'] = 'stopped'
            tunnels.save_state(directory, state)
            with patch.object(tunnels.os, 'kill', side_effect=ProcessLookupError):
                self.assertEqual(tunnels.wait_for_url(directory, 1, 123), '')


class TunnelLifecycle(unittest.TestCase):
    def run_services(self, scripts, check, probe=lambda _: True):
        """Real disposable child processes, fake provider commands and HTTPS checks."""
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / 'tunnels'
            commands = {key: [sys.executable, '-u', '-c', code] for key, code in scripts.items()}
            stopped, errors, children = threading.Event(), [], []
            popen = subprocess.Popen

            def launch(*args, **kwargs):
                process = popen(*args, **kwargs)
                children.append(process)
                return process

            def run():
                try:
                    tunnels.serve(directory, 'http://127.0.0.1:8080', stopped,
                                  interval=0.01, retry=0.04, probe=probe)
                except BaseException as error:
                    errors.append(error)

            with patch.object(tunnels, 'commands', return_value=commands), \
                    patch.object(tunnels.subprocess, 'Popen', side_effect=launch), \
                    redirect_stdout(io.StringIO()) as output:
                worker = threading.Thread(target=run)
                worker.start()
                try:
                    check(directory)
                finally:
                    stopped.set()
                    worker.join(timeout=7)
                self.assertFalse(worker.is_alive(), 'Tunnel manager did not stop')
                self.assertFalse(errors, errors)
                self.assertTrue(all(child.poll() is not None for child in children), 'Leaked tunnel process')
                return output.getvalue()

    def wait_state(self, directory, predicate):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            state = tunnels.read_state(directory)
            if predicate(state):
                return state
            time.sleep(0.01)
        self.fail(f'State did not converge: {state}')

    @staticmethod
    def service(key, *, lifetime=10):
        return f'import time; print({URLS[key]!r}); time.sleep({lifetime})'

    def test_all_three_start_and_are_cleaned_up(self):
        def check(directory):
            self.wait_state(directory, lambda s: len(s) == 3 and all(e['status'] == 'ready' for e in s.values()))
        output = self.run_services({key: self.service(key) for key in URLS}, check)
        for key in URLS:
            self.assertIn('::notice title=iDroid · ' + tunnels.PROVIDERS[key][0], output)

    def test_failed_backups_do_not_block_cloudflare(self):
        def check(directory):
            self.wait_state(directory, lambda s: s.get('cloudflare', {}).get('status') == 'ready' and
                            s.get('localhost', {}).get('status') == 'stopped' and
                            s.get('pinggy', {}).get('status') == 'stopped')
            self.assertEqual(tunnels.wait_for_url(directory, 0.1, os.getpid()), URLS['cloudflare'])
        output = self.run_services({'cloudflare': self.service('cloudflare'),
                                    'localhost': 'raise SystemExit(1)', 'pinggy': 'raise SystemExit(1)'}, check)
        self.assertIn('the guest is still running', output)

    def test_cloudflare_dns_delay_does_not_block_backup(self):
        allow_cloudflare = threading.Event()

        def check(directory):
            self.wait_state(directory, lambda s: s.get('pinggy', {}).get('status') == 'ready')
            self.assertEqual(tunnels.wait_for_url(directory, 0.1, os.getpid()), URLS['pinggy'])
            allow_cloudflare.set()
            self.wait_state(directory, lambda s: s.get('cloudflare', {}).get('status') == 'ready')
        self.run_services({key: self.service(key) for key in ('cloudflare', 'pinggy')}, check,
                          probe=lambda url: url != URLS['cloudflare'] or allow_cloudflare.is_set())

    def test_link_rotation_and_partial_writes(self):
        rotated = 'https://rotated-guest.lhr.life'
        script = (f'import time,sys; print({URLS["localhost"]!r}); time.sleep(0.2); '
                  f'sys.stdout.write({rotated[:20]!r}); sys.stdout.flush(); time.sleep(0.1); '
                  f'print({rotated[20:]!r}); time.sleep(10)')

        def check(directory):
            self.wait_state(directory, lambda s: s.get('localhost', {}).get('status') == 'ready')
            self.wait_state(directory, lambda s: s.get('localhost', {}).get('url') == rotated and
                            s['localhost']['status'] == 'ready')
        output = self.run_services({'localhost': script}, check)
        self.assertIn(rotated, output)

    def test_dead_tunnel_leaves_others_running(self):
        def check(directory):
            self.wait_state(directory, lambda s: s.get('cloudflare', {}).get('status') == 'stopped' and
                            s.get('pinggy', {}).get('status') == 'ready')
            self.assertEqual(tunnels.wait_for_url(directory, 0.1, os.getpid()), URLS['pinggy'])
        self.run_services({'cloudflare': self.service('cloudflare', lifetime=0.15),
                           'pinggy': self.service('pinggy')}, check)

    def test_temporary_http_failure_can_recover(self):
        healthy = threading.Event()
        healthy.set()

        def check(directory):
            self.wait_state(directory, lambda s: s.get('pinggy', {}).get('status') == 'ready')
            healthy.clear()
            self.wait_state(directory, lambda s: s.get('pinggy', {}).get('status') == 'pending')
            healthy.set()
            self.wait_state(directory, lambda s: s.get('pinggy', {}).get('status') == 'ready')
        output = self.run_services({'pinggy': self.service('pinggy')}, check,
                                   probe=lambda _: healthy.is_set())
        self.assertIn('while it recovers', output)

    def test_unavailable_and_all_failed_are_nonfatal(self):
        # Missing SSH is just another best-effort provider failure.
        with tempfile.TemporaryDirectory() as temporary, redirect_stdout(io.StringIO()) as output:
            directory = Path(temporary)
            with patch.object(tunnels, 'commands', return_value={key: ['/does-not-exist'] for key in URLS}):
                tunnels.serve(directory, 'http://127.0.0.1:8080', threading.Event())
            self.assertTrue(all(entry['status'] == 'unavailable' for entry in tunnels.read_state(directory).values()))
            self.assertIn('guest will stay up', output.getvalue())
