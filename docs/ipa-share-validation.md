<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Files → Share validation before v0.14.1

These results cover the two earlier iOS builds. The v0.14.1 update uses one
[rebuilt kernel](../vendor/README.md#ios-share-lookup-kernels) with the same
phone lookup change for both settings. The checks below have not been repeated
on v0.14.1.

The pinned iPhone firmware can list iDroid's Share extension by UUID while
identifier-based activation fails. `pkd` refuses its own cached LaunchServices
map/unredaction check, falls back to a system-appex lookup and gets no record.
Allowing only `lsd`'s query about `pkd` was insufficient.

The two kernels used for these checks include a
query-only phone compatibility exception for `lsd` inspecting `pkd` and `pkd`
inspecting itself, alongside the existing `locationd` exception. Internal profile
and path checks retain the applied profile. Credentials, launch jobs,
entitlements, vouchers, the installer and firmware are unchanged. This is not
full XNU sandbox-policy emulation. Because the no-operation query has no access
operation to distinguish, other such self-queries by `pkd` observe the same
answer; the guest must not be treated as a security boundary.

## Actual UI checks

Tests run in the user's fork on a separate branch, with a run-ID concurrency
group, a fresh runner/volume, only `127.0.0.1:8080` published, and no tunnels.
Production was not controlled or restarted. No upstream PR was updated.

The self-written, unencrypted fixture is `dev.idroid.share-smoke`. A pass requires
the real Files icon and process, Files' Share menu, iDroid preview, Cancel without
queue/receipt/app, a distinct second preview, explicit Install, the exact final
bundle receipt, and Open showing the `ShareSmoke` process and blue `IPA SHARE OK`
screen. Opening the assistant or directly submitting an installer queue is not
a Share test. `registering` is an intermediate receipt, not completion.

| Graphics | Image | Test run | Result |
| --- | --- | --- | --- |
| CPU | Standard | `52426641752` | Full preview → Cancel → Install → Open passed |
| CPU | Sileo | `52426640945` | Full preview → Cancel → Install → Open passed |
| vGPU | Standard | `52428148781` | Full preview → Cancel → Install → Open passed |
| vGPU | Sileo | `52432078282` | Blocked before Share: Files process started, display stopped updating |

Both CPU passes used Actions test commit
`9dc4e7cd2fde05cf48fcdad6c30aed020935e9a0`. Earlier vGPU runs stopped before
activation because Files' icon was still gray; they refused to tap it and do not
establish an activation failure. The retries use commit
`c62eb3d4b9ac6d150989f0f27c0397feafb4944a`, the exact same kernel binaries and a
longer cold-icon wait. The standard retry passed. The Sileo retry
`52428148688` reached Files but subsequent taps happened before its controls
rendered; it never reached Share. A later retry uses
`1f97e20dc02d1589f85d218be013216095686a4d` and gates each step on the rendered
controls, still with identical kernel binaries. That run (`52430361035`) stopped
before Files when SpringBoard reset to the widget Home page during startup.
The navigation retry at `eabf017e4e2fa6eddcbb493c724db2b23137668b` recognizes
that page before a bounded corrective swipe, and still refuses to tap without
the real blue Files icon. It launched the `Files` process, but the viewer stayed
at frame 34 throughout the three-minute controls wait, still showing the pressed
Home icon. This is not an activation or installation pass; its cause is not
established, and no claim is made that vGPU + Sileo works reliably. Use CPU
rendering for Sileo. No guest restart, blind tap, direct queue or changed graphics
settings were used to force a pass. Tweak loading is off in this matrix;
installing a tweak or testing an arbitrary third-party IPA is not claimed.

SHA-256 of each successful run's visible `opened-fixture.jpg`:

| Configuration | Screenshot SHA-256 |
| --- | --- |
| CPU / Standard | `7ca60a7f2e0f36c4b4ce9c1acfa8a74b1b4df42505f7df223ed6d5357c2da7de` |
| CPU / Sileo | `28379822a8de40bced8e0de5384d4eab16f5191f79995f7233e14eac30c03425` |
| vGPU / Standard | `b816429498e9c65272b796c7acd0f4814ead057af735a395f0e60240dbfdc190` |

The tested [diagnostic snapshot](https://github.com/assnssters/iDroid-On-Action/tree/eabf017e4e2fa6eddcbb493c724db2b23137668b/tests/share-fixture)
contains the self-written fixture sources;
[`scripts/check-share.py`](https://github.com/assnssters/iDroid-On-Action/blob/eabf017e4e2fa6eddcbb493c724db2b23137668b/scripts/check-share.py)
is the UI harness. Its artifacts contain screenshots and logs, not extracted
firmware binaries. Run IDs above are audit labels: all 19 owned disposable Share
runs and their artifacts were removed after saving and checking their local
copies. The temporary remote `test/ipa-share` branch was also removed. No
production run or user-created resource was included in cleanup.

For this workspace, complete downloaded artifacts, metadata and logs are under
`/tmp/opencode/share-release-cloud-backup/`. The diagnostic commits are also
preserved in `/tmp/opencode/ipa-share-diagnostics-eabf017.bundle`, so deleting
the temporary remote branch did not discard the test implementation. Local
diagnostic worktrees are retained as investigation evidence, not release inputs.

## Offline and rebuild checks

- iDroid host suite: 173 tests, 16 skipped, exit 0.
- Production Actions suite: 23 tests, exit 0; selection covers all six systems,
  vGPU and independent Sileo/tweak settings.
- Both variants pass 400 query/enforcement/identity/path/caller/applied-bit
  combinations plus missing-PID controls, including tests run from the archive.
- Native ARM64 `msgtest`, `psettest`, `surfaceexittest`: exit 0 in all four initial
  matrix runs.
- Actionlint, ShellCheck preparation scripts and whitespace checks pass.
- Both kernels rebuild from the complete archived sources in a second directory.
  The stripped files differ only in the 20-byte GNU build-ID descriptor at offset
  472; all other bytes match. This is not a bit-for-bit reproducibility claim.
- No compilation, extra boot, guest network probe or tunnel change is added to
  normal session startup.

The standard and Sileo binary SHA-256 values are listed in
[the earlier component list](https://github.com/assnssters/iDroid-On-Action/blob/7cca09cb580834fac262b8f005c9aaf263b50a03/vendor/README.md). The tested archive SHA-256 is
`542fc546ea19ed27bb7fd08908e1b88453e084ede06f72c3957ea4a9b4404ad2`.
The production source pin at the time was `7d616fcc266e2d9521ac2bb167d9cb19045a0952`.
Its standard kernel sources match the bundled standard sources; the viewer,
entrypoint, firmware downloader, IPA worker and preflight bytes are unchanged
from the `50773a47` pin used in the isolated UI tests.

## Remaining limits

The assistant's **Choose a file** sheet can still be blank on Linux. Use
**Files → Share → iDroid** instead. Browser upload and Android folder/clipboard
integration are not added. Only trusted, unencrypted arm64 IPAs are supported;
this does not decrypt protected apps or guarantee that every app will run.
iPadOS and the four other systems do not receive these phone-only kernels.
The experimental vGPU + Sileo combination remains unverified for Share because
its display stalled before the Share sheet in the final test.
