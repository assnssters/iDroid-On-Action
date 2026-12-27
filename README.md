# iDroid-On-Action

Run [iDroid](https://github.com/tiann/iDroid#running-in-docker) on a temporary ARM64 GitHub Actions runner. A Cloudflare Quick Tunnel forwards HTTPS and WebSocket traffic to the Docker web viewer on `127.0.0.1:8080`.

> **Access:** Anyone with the tunnel URL can view and control the iPhone. On a public repository, the Actions page and logs expose the URL. Use a private repository for private sessions and avoid entering sensitive information.

## Start a session

1. Open [Actions → iDroid](https://github.com/assnssters/iDroid-On-Action/actions/workflows/idroid.yml) and choose **Run workflow**. Select the session length (default: 30 minutes) and maximum stream width (default: 540 pixels).
2. Open the **idroid** job. The startup step shows the firmware download and installation logs. A fresh runner downloads about 11 GB from Apple and prepares the filesystem before the viewer starts. This can take several minutes.
3. Follow the `https://….trycloudflare.com` link in **Live logs**. The timer starts when Cloudflare provides the URL. It may take a few seconds for the link to open. The first frame may show the boot logo while iOS finishes setting up.
4. The job streams `[iDroid]` and `[cloudflared]` logs in the background. Closing the GitHub tab leaves the job running. Use **Cancel workflow** to end it early.

## Startup and Internet access

Each session boots iOS once. The runner pulls the [tested ARM64 image](https://github.com/tiann/iDroid/commit/ebe84c3238fdfadeff7a15046a05d16907e0330a) by digest while downloading the viewer, its Python dependencies and cloudflared. There is no Xcode job, Docker image build or guest network test. The tunnel opens as soon as the viewer starts listening.

The Docker entrypoint installs the prebuilt iOS `idroid-dns` bridge from a read-only mount at `/opt/idroid/guest/idroid-dns`. This lets iOS resolve domain names over the container's connection. A cellular signal or Wi-Fi icon is not required.

[`vendor/idroid-dns-arm64e.tar.gz`](vendor/idroid-dns-arm64e.tar.gz) contains the unmodified `guest-dns/idroid-dns` from [tiann/iDroid's Xcode 27.2 build](https://github.com/tiann/iDroid/actions/runs/52141004004), the [corresponding source](https://github.com/tiann/iDroid/tree/e3aeb396eed1347de1facd94cec3c09043c2ce0e/guest/dns), entitlements, build script, checksums and GPL-3.0-or-later license. Keeping the bundle here lets sessions start after the original CI artifact expires. The iOS binary's SHA-256 is `04eb8a60fba68eb0ba5088e6475b07a81383cd5e16819e826efac730f00e8c62`.

## Remote display and input

The workflow mounts the [pinned viewer](https://github.com/assnssters/iDroid/blob/f324a6c55624ee5345542b83bcc23c44367cb536/docker/web-panel.py) and its WebSocket dependencies read-only. It verifies the downloaded files against pinned SHA-256 digests. The upstream kernel and firmware tools are unchanged.

- **WebSocket** in the status line means touch events can travel in order without waiting for a reply after each event. The viewer sends the current screen with the page when available and skips outdated frames when the connection falls behind.
- **MJPEG** means the browser fell back to a JPEG stream and HTTP controls. If gestures lag, check whether your network allows WebSocket connections, then reload the page.
- Choose **400 px** for limited bandwidth, **540 px** for everyday remote use or **720 px** for sharper text. This setting changes the transmitted image width. The guest keeps its original display resolution.

The workflow runs manually, one session at a time. The entire job counts toward your Actions usage. Each job has its own Docker volume (`idroid-data:/data`); the runner, volume and URL expire together when the job ends.
