#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Best-effort, account-free HTTPS tunnels to the host-side viewer only."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import threading
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


PROVIDERS = {
    'cloudflare': ('Cloudflare', r'(?:[a-z0-9-]+\.)+trycloudflare\.com'),
    'localhost': ('localhost.run', r'(?:[a-z0-9-]+\.)+(?:lhr\.life|localhost\.run)'),
    'pinggy': ('Pinggy', r'(?:[a-z0-9-]+\.)+(?:pinggy-free\.link|pinggy\.link|pinggy\.online)'),
}
ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')


def find_urls(provider, text):
    pattern = r'https://' + PROVIDERS[provider][1] + r'(?=[\s/|\x1b]|$)'
    urls = re.findall(pattern, ANSI.sub('', text), re.IGNORECASE)
    # localhost.run's welcome banner contains documentation, not just the tunnel.
    return [url for url in urls if urlsplit(url).hostname not in
            ('admin.localhost.run', 'www.localhost.run', 'docs.localhost.run')]


def probe_viewer(url):
    try:
        request = Request(url + '/api/status', headers={'User-Agent': 'iDroid-tunnel-check/1.0'})
        with urlopen(request, timeout=5) as response:
            status = json.loads(response.read(65536))
            # A booting guest is fine; a provider's HTML landing page is not.
            return response.status == 200 and isinstance(status, dict) and all(
                key in status for key in ('connected', 'power', 'frames'))
    except (OSError, ValueError, HTTPException):
        return False


def commands(directory, origin):
    target = urlsplit(origin)
    if target.scheme != 'http' or target.hostname != '127.0.0.1' or target.port != 8080:
        raise ValueError('Expected the loopback viewer at http://127.0.0.1:8080')
    # Do not offer the runner's keys, agent or SSH configuration to a free service.
    ssh = ['ssh', '-F', '/dev/null', '-T', '-a', '-x',
           '-o', 'BatchMode=yes', '-o', 'IdentityFile=none', '-o', 'IdentityAgent=none',
           '-o', 'IdentitiesOnly=yes', '-o', 'StrictHostKeyChecking=accept-new',
           '-o', f'UserKnownHostsFile={directory}/known_hosts', '-o', 'ConnectTimeout=10',
           '-o', 'ConnectionAttempts=1', '-o', 'ExitOnForwardFailure=yes',
           '-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=3']
    return {
        'cloudflare': [str(directory.parent / 'cloudflared'), 'tunnel', '--no-autoupdate',
                       '--protocol', 'http2', '--url', origin],
        'localhost': ssh + ['-R', '80:127.0.0.1:8080', 'nokey@localhost.run'],
        'pinggy': ssh + ['-p', '443', '-R', '0:127.0.0.1:8080', 'free@free.pinggy.io'],
    }


def save_state(directory, state):
    temporary = directory / 'state.tmp'
    temporary.write_text(json.dumps(state))
    temporary.replace(directory / 'state.json')


def read_state(directory):
    try:
        return json.loads((directory / 'state.json').read_text())
    except (OSError, ValueError):
        return {}


def serve(directory, origin, stopped, *, interval=0.5, retry=5, probe=probe_viewer):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    state = {key: {'name': name, 'status': 'starting', 'url': ''}
             for key, (name, _) in PROVIDERS.items()}
    processes, readers, writers, pending, checked, failures, recent = {}, {}, {}, {}, {}, {}, {}

    def report(key, status, url=''):
        state[key].update(status=status, url=url)
        save_state(directory, state)

    save_state(directory, state)
    try:
        for key, command in commands(directory, origin).items():
            try:
                writers[key] = (directory / f'{key}.log').open('wb')
                readers[key] = (directory / f'{key}.log').open(errors='replace')
                processes[key] = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                                  stdout=writers[key], stderr=subprocess.STDOUT)
            except OSError as error:
                report(key, 'unavailable')
                print(f'::warning::{state[key]["name"]} unavailable: {error}. Continuing.', flush=True)

        with ThreadPoolExecutor(max_workers=3) as pool:
            while not stopped.is_set():
                for key, process in processes.items():
                    text = readers[key].read()
                    for line in ANSI.sub('', text).splitlines():
                        if line.strip() and not line.startswith('RB: '):
                            print(f'[{key}] {line}', flush=True)
                    # A subprocess can split a URL across separate writes/reads.
                    recent[key] = (recent.get(key, '') + text)[-32768:]
                    urls = find_urls(key, recent[key])
                    if urls and urls[-1] != state[key]['url']:
                        report(key, 'pending', urls[-1])
                        checked[key] = 0
                        failures[key] = 0
                    if process.poll() is not None:
                        if state[key]['status'] != 'stopped':
                            report(key, 'stopped', state[key]['url'])
                            print(f'::warning::{state[key]["name"]} stopped. Use another link; '
                                  'the guest is still running.', flush=True)
                        continue
                    task = pending.get(key)
                    if task and task[1].done():
                        url, future = pending.pop(key)
                        if url == state[key]['url']:
                            if future.result():
                                failures[key] = 0
                                if state[key]['status'] != 'ready':
                                    report(key, 'ready', url)
                                    print(f'::notice title=iDroid · {state[key]["name"]}::{url}', flush=True)
                            else:
                                failures[key] = failures.get(key, 0) + 1
                                if failures[key] == 3 and state[key]['status'] == 'ready':
                                    report(key, 'pending', url)
                                    print(f'::warning::{state[key]["name"]} is not responding. '
                                          'Use another link while it recovers.', flush=True)
                    url = state[key]['url']
                    if url and key not in pending and time.monotonic() - checked.get(key, 0) >= retry:
                        pending[key] = (url, pool.submit(probe, url))
                        checked[key] = time.monotonic()
                if not any(process.poll() is None for process in processes.values()):
                    print('::warning::No tunnels are running. The guest will stay up until the session ends.',
                          flush=True)
                    break
                stopped.wait(interval)
    finally:
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
        for key, process in processes.items():
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            report(key, 'stopped', state[key]['url'])
        for stream in [*readers.values(), *writers.values()]:
            stream.close()


def wait_for_url(directory, timeout, pid):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = read_state(directory)
        for key in PROVIDERS:
            if state.get(key, {}).get('status') == 'ready':
                return state[key]['url']
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.5)
    return ''


def summary(directory):
    print('## Viewer links\n\nAnyone with a link can view and control this guest.\n')
    print('| Tunnel | Viewer |\n| --- | --- |')
    state = read_state(directory)
    for key, (name, _) in PROVIDERS.items():
        entry = state.get(key, {})
        value = (f'[Open viewer]({entry["url"]})' if entry.get('status') == 'ready'
                 else entry.get('status', 'starting'))
        print(f'| {name} | {value} |')
    print('\nSee **Live logs** for links that become ready later or change. '
          'Pinggy Free expires after 60 minutes and may show a browser confirmation. '
          'localhost.run can rotate its free domain. A failed tunnel does not stop the guest.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'wait', 'summary'))
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--pid', type=int, default=0)
    args = parser.parse_args()
    directory = Path(os.environ['RUNNER_TEMP']) / 'tunnels'
    if args.action == 'wait':
        print(wait_for_url(directory, args.timeout, args.pid))
    elif args.action == 'summary':
        summary(directory)
    else:
        stopped = threading.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stopped.set())
        serve(directory, os.environ['ORIGIN'], stopped)


if __name__ == '__main__':
    main()
