# iDroid-On-Action

Run **iOS, iPadOS, macOS, watchOS, tvOS or HomeView** with [iDroid](https://github.com/assnssters/iDroid/tree/docker/mobile-controls/docker) on a temporary ARM64 GitHub Actions runner. Cloudflare Quick Tunnel, localhost.run and Pinggy forward HTTPS and WebSocket traffic to the same Docker web viewer on `127.0.0.1:8080`, without accounts or login tokens.

> **Access:** Anyone with the tunnel URL can view and control the guest. On a public repository, the Actions page and logs expose the URL. Use a private repository for private sessions and avoid entering sensitive information.

## Start a session

### Docker Compose on your own ARM64 machine

[`compose.yml`](compose.yml) enables **privileged iOS + Sileo + tweak loading + full vGPU composition**,
the DNS bridge, IPA assistant and the existing multitouch/fullscreen/FPS viewer:

```sh
docker compose up -d --build
docker compose logs -f idroid graphics
```

Open **http://127.0.0.1:8080**. Use native ARM64 Linux (kernel 5.13+), preferably
16 GB RAM and at least 50 GB free disk. The build prepares the verified components;
the first start downloads firmware. The named volume preserves guest data and packages.
No tunnel or Actions run is started. Do not use `down -v` if you want to keep your data.

The `idroid` service uses **the exact pinned Sileo image from Actions**, not a custom
Ubuntu runtime. Its kernel, DNS bridge, assistant, Sileo bootstrap, entrypoint and
pure-Python viewer dependencies use the same sources and checksums as the workflow.
A separate `prepare` service publishes those files without booting iOS. After it
finishes, the launcher copies the same files that Actions bind-mounts, then executes
the workflow's entrypoint under the image's `tini`. No `apt-get` step changes the
`idroid` container's Linux runtime, and no Docker socket is needed.

The guest options match **iOS + Sileo + tweaks, vGPU on** in Actions, including
the camera exclusion, rendering compatibility flags and 30 Hz refresh. `backboardd`
stays on vGPU, not Hybrid; the CPU-only `CA_DISABLE_ASYNCHRONOUS=1` flag is absent.
The separate `graphics` service runs the same verified `gpu-host` on Ubuntu 24.04
with Mesa, `LP_NUM_THREADS=3` and `--no-pool --no-frame-hint`, outside the unchanged
iOS image. **One host-side compatibility difference:** Compose builds Mesa 25.0.7
Lavapipe with the [upstream AArch64 CPU-feature query fix](docs/compose-gpu-sigill.md)
and LLVM 18, rather than relying on Ubuntu's packaged driver version. This addresses a
known JIT instruction-selection bug on CPUs whose exposed features differ from
their model name, such as a Neoverse-V2 VM without SVE. The first graphics build
takes longer; it compiles the driver without booting a guest or running tests.
Compose waits for the graphics readiness log before booting the guest once and
shares its Unix socket read-only with iOS. The guest driver comes from the same
verified v0.13.0 APK as Actions. Keep `IDROID_EXTRA_ARGS` unset to retain the
workflow's arguments. The requested privileged access, persistent data
volume and local viewer are Compose-specific; GitHub runner cleanup, session timers
and tunnels are not started. The Actions workflow itself is unchanged.

To update, run `git pull --ff-only` followed by
`docker compose up -d --build --force-recreate`. This rebuilds preparation files and
recreates the containers while preserving `idroid-full-data`. Existing firmware,
packages, preferences and host resources are not reset to a fresh Actions session,
so identical behavior on every host is not guaranteed.

Privileged mode grants extensive host access: run only on a trusted, dedicated machine.
The viewer has no authentication; binding to the network with `IDROID_BIND_HOST=0.0.0.0`
exposes guest control. vGPU uses software Vulkan on CPU here, as on the Actions runner;
it does not promise physical GPU acceleration. **vGPU + Sileo is experimental:** an
earlier Share test stalled, and the previous Compose runtime hit a `backboardd`
Metal-context assertion. Enabling it is not a verified fix for either issue.
The Mesa backport targets a separate `graphics` exit-132/SIGILL report; its
effect on that user's host has not yet been verified.
Tweak loading is enabled, but install a compatible rootless injector and trusted tweaks
in Sileo yourself. Android-only integrations and the Linux file-picker limitation remain.

### GitHub Actions

1. Open [Actions → iDroid](https://github.com/assnssters/iDroid-On-Action/actions/workflows/idroid.yml) and choose **Run workflow** on `main`. Pick a **Guest system** (default: iOS), session length (default: 30 minutes) and maximum stream width (default: 540 pixels). On iOS and iPadOS, check [Enable vGPU](#vgpu) to try Metal rendering. [Sileo and tweak settings](#sileo-and-tweaks) apply only to iOS.
2. Open the **idroid** job to follow firmware download and installation. A fresh runner downloads 5–14 GB from Apple, depending on the selected system. This can take several minutes.
3. Open a verified viewer link from **Live logs** or the run's **Summary → Viewer links**. All three tunnels start in parallel. The timer starts as soon as one viewer URL responds, or after 60 seconds if all are still unavailable. The viewer can open while the guest is still starting. In ARM64 tests, iPadOS and macOS took about 40 seconds to send their first frame after the viewer started. The first frame may show the boot logo.
4. The job streams `[iDroid]`, `[cloudflare]`, `[localhost]`, `[pinggy]` and, where applicable, `[graphics]` logs. New or changed viewer links appear as notices in **Live logs**. Closing the GitHub tab leaves the job running. Use **Cancel workflow** to end it early.

### Backup viewer links

| Tunnel | Free service limits |
| --- | --- |
| **Cloudflare** (primary) | Temporary `trycloudflare.com` URL; DNS or tunnel availability can be delayed. |
| **[localhost.run](https://localhost.run/docs/free-tier/)** (backup) | Shared free bandwidth; the domain can rotate during a session. Use the latest verified link in Live logs. |
| **[Pinggy](https://pinggy.io/)** (backup) | Free tunnel expires after **60 minutes**, even in a longer Actions session. A browser may ask you to confirm the visit first. |

The [tunnel manager](scripts/tunnels.py) checks each public URL's `/api/status`, not merely the provider's startup message, before announcing it as ready. This tests the host viewer, **not guest Internet access**. Slow or failed backups do not delay a working link or stop the guest. If Cloudflare is delayed, a working backup can be used immediately; Cloudflare continues trying in the background. If every tunnel fails, the guest and session timer still run, with a warning rather than a restart. The workflow does not renew free tunnels to bypass provider time limits.

All links control the **same guest**, not separate boots. Each provider terminates HTTPS and can access traffic passing through it. Do not enter secrets. No account key, SSH agent or runner SSH configuration is sent to localhost.run or Pinggy.

## Systems and controls

| Guest | Device | Getting started |
| --- | --- | --- |
| **iOS 27.2.1** | iPhone 14 | Touch, Home, Power, volume and Control Center. The [iDroid app](#idroid-app-on-ios) is installed automatically. |
| **iPadOS 27.2.1** | iPad mini (6th generation) | The same touch controls with a tablet display. |
| **macOS 27.2.1** | MacBook Air (M1) | User `darwin`, password `darwin`. Click the screen to focus it. Use the mouse, scroll wheel and US keyboard or tap **Keyboard** on mobile. Choose 1280 px for the 1280 × 800 desktop. |
| **watchOS 27.2** | Apple Watch Series 9 | Press **Crown** to wake the watch or open the app grid. Tap an icon to open it. Use **Up**, **Down** or the scroll wheel to turn the Crown. **Side** can put the display to sleep. |
| **tvOS 27.3** | Apple TV 4K | Swipe on the screen like a remote touchpad and tap to select. Use the remote buttons or focus the display and press arrows, Enter or Escape. |
| **HomeView 27.3** | Apple HomeView | From the clock, swipe up from the bottom edge or tap **Home** once. The app grid can take about 15 seconds to appear. Swipe up inside it to scroll. After inactivity, the clock returns. |

macOS, watchOS, tvOS and HomeView are experimental. The standalone watch starts at the watch face without iPhone pairing. Timers may wait for a phone restore.

## vGPU

| Guest | **Enable vGPU** off (default) | **Enable vGPU** on |
| --- | --- | --- |
| iOS, iPadOS | Direct CPU rendering | Experimental Metal rendering through the virtual GPU |
| macOS, watchOS, tvOS, HomeView | vGPU required and enabled automatically | vGPU enabled |

The run title shows the active mode, **CPU** or **vGPU**. On iOS, either mode works with the iDroid app and the same Sileo and tweak options. With vGPU off on iOS or iPadOS, the workflow skips the graphics setup and driver download.

With **vGPU**, `reims-vgpu` and `metal2vulkan` translate Metal commands to Vulkan. Mesa Lavapipe runs them on the ARM64 runner's CPU. This can help apps that require Metal, but it can also make the interface slower. The guest refresh rate is set to 30 Hz in this mode; actual FPS can be much lower.

In ARM64 tests with vGPU enabled, iPhone and iPad Home Screen icons took about two minutes to load after the viewer started. Wait for the page to change before tapping an icon after a swipe. If iOS or iPadOS feels sluggish, leave the box unchecked on the next run.

**With Sileo, prefer CPU rendering.** The final vGPU + Sileo Share test launched Files but stopped updating the display before reaching Share. That combination is not validated; standard vGPU and both CPU configurations passed the full IPA flow.

## iDroid app on iOS

From the Home Screen with widgets, swipe left once. Look for **iDroid** (a green robot on white) on the second page, with or without Sileo. While iOS finishes loading icons, you can tap the gray square labeled **iDroid**.

**Use Files → Share → iDroid for IPA files.** Check the app details in the preview, then choose **Install** or **Cancel**. Cancel discards the staged file without installing it. After a successful installation, choose **Open**. The [validation notes](docs/ipa-share-validation.md) record the tested configurations and limitations.

Wait for Files' blue folder icon and for its controls and file list to finish rendering before using Share, especially with vGPU enabled.

**Choose a file remains limited:** in ARM64 tests it displayed a blank sheet. Swipe down from the top of that sheet to dismiss it, then use Files' Share action instead. This fix does not add browser uploads or Android folder/clipboard integration to Linux.

The workflow [extracts the signed app and installer](scripts/prepare-ios.sh) from the official [v0.12.0 APK](https://github.com/tiann/iDroid/releases/tag/v0.12.0). A [Docker worker](https://github.com/assnssters/iDroid/blob/7d616fcc266e2d9521ac2bb167d9cb19045a0952/docker/guest-share.py) handles confirmed `.ipa` and `.tipa` requests and the guest installer reports the result. Use only trusted, unencrypted arm64 builds. Each archive must contain one application and fit within the available space (4 GiB maximum unpacked). The browser has no direct upload facility, and the Android folder and clipboard options require an Android host.

## Startup and Internet access

Each session boots one guest once. The runner pulls the [standard ARM64 image](https://github.com/tiann/iDroid/commit/ebe84c3238fdfadeff7a15046a05d16907e0330a) by digest or uses the Sileo build below. It prepares the viewer, Python dependencies, cloudflared and guest components in parallel. No Xcode job, Docker image build or guest network test runs at startup. The three tunnels start as soon as the viewer starts listening; their URL checks do not wait for a guest frame.

The [firmware downloader](https://github.com/assnssters/iDroid/blob/7d616fcc266e2d9521ac2bb167d9cb19045a0952/docker/fetch-firmware.py) requests only the required IPSW members using explicit byte ranges. This avoids HTTP 501 on Apple CDN nodes that reject suffix ranges. Apple TV uses the complete OTA archive. If a large transfer stays below 2 MiB/s for three consecutive progress reports, the downloader can reconnect and resume from the last byte written, up to twice per file. The image's `fwprep` installs the selected firmware.

The entrypoint stages a prebuilt DNS bridge before boot: `idroid-dns` on iOS and iPadOS, `idroid-dns-mac` on macOS and the iOS bridge adapted by `fwprep tv-binary` on tvOS and HomeView. The bridge uses the container's connection, independently of Wi-Fi and cellular icons. watchOS has no iDroid DNS daemon.

See [prebuilt components](vendor/README.md) for sources, checksums, licenses and build instructions. Firmware and session data stay on the disposable runner.

## Sileo and tweaks

Both checkboxes default to off. Selecting either on a system other than iOS produces a warning and starts that system with both options off.

| Enable Sileo | Enable tweak loading | Result |
| --- | --- | --- |
| Off | Off | Standard iOS session. No Sileo downloads. |
| On | Off | Sileo 2.5.1, Procursus, apt and dpkg under `/var/jb`. You can manage packages with tweak loading disabled. |
| On | On | The same setup with iDroid's `--tweaks` option enabled. |
| Off | On | Standard session with a warning. Tweak loading requires Sileo. |

After iOS finishes starting, swipe left on the Home Screen to find **Sileo**. Tweak loading requires a compatible rootless injector and tweaks installed in the guest. The workflow does not install either automatically. Use only trusted packages: they can change guest data or cause crashes. Relaunch affected apps after installing a tweak. Packages that require a full reboot cannot carry over to another run because the runner and its storage are temporary.

Sileo sessions use an [earlier official ARM64 build](https://github.com/tiann/iDroid/commit/df9f5722b460d08635acc0d4458911d15738fd2f) that supports `--sileo`. [Preparation](scripts/prepare-sileo.sh) uses iDroid's `fwprep sileo`, Java bootstrap and the same v0.12.0 APK as the iDroid app. It downloads Procursus and Sileo directly from their projects and verifies the inputs before installation. The [entrypoint](https://github.com/assnssters/iDroid/blob/7d616fcc266e2d9521ac2bb167d9cb19045a0952/docker/entrypoint.sh) copies the prepared files after firmware extraction and refreshes launch jobs before iOS starts.

## Remote display and input

The workflow mounts the [pinned viewer](https://github.com/assnssters/iDroid/blob/7d616fcc266e2d9521ac2bb167d9cb19045a0952/docker/web-panel.py) and its WebSocket dependencies read-only after verifying SHA-256 digests. iOS also mounts a [matching rebuilt kernel](vendor/README.md#ios-share-lookup-kernels) for Share lookup compatibility. Other systems keep the image's original kernel; all systems keep the image's `fwprep`.

- Use up to **five fingers** on iOS and iPadOS. Long presses reach the guest; the browser's image menu is suppressed.
- **Fullscreen** hides the bottom controls. On browsers without native fullscreen, the display expands within the tab. Select **Exit fullscreen** to restore the controls.
- **FPS** counts decoded WebSocket frames per second. A still screen can show 0 because the panel sends changes only. **ms** measures the round trip between the browser and the viewer, excluding guest processing and rendering time. With MJPEG, the readout uses the panel frame count and the duration of a status request.
- **WebSocket** in the status line means touch events can travel in order without waiting for a reply after each event. The viewer sends the current screen with the page when available and skips outdated frames when the connection falls behind.
- **MJPEG** means the browser fell back to a JPEG stream and HTTP controls. If gestures lag, check whether your network allows WebSocket connections, then reload the page.
- Choose **400 px** for limited bandwidth, **540 px** for everyday remote use or **720**, **1080** or **1280 px** for sharper text. This caps the transmitted image width. The guest keeps its original display resolution.

The workflow runs manually, one session at a time. The entire job counts toward your Actions usage. Each job has its own Docker volume (`idroid-data:/data`); the runner, volume and URL expire together when the job ends.

## Offline checks

On Linux with Bash, Python 3 and PyYAML, run `python3 -B -m unittest discover -s tests`. The tests verify the workflow defaults, archive checksums, the query-only kernel patch scope, driver selection and Docker arguments for every combination of system, vGPU, Sileo and tweak settings. They also check tunnel URL validation, delayed DNS, failed backups, domain rotation and child-process cleanup. The checks use stubs, contact no tunnel providers and download no firmware. Real Files Share checks run only in separate, loopback-only disposable guests; see [validation notes](docs/ipa-share-validation.md).
