# iDroid-On-Action

Run [iDroid](https://github.com/tiann/iDroid#running-in-docker) on a temporary ARM64 GitHub Actions runner. A Cloudflare Quick Tunnel forwards HTTPS and WebSocket traffic to the Docker web viewer on `127.0.0.1:8080`.

## Start a session

1. Open [Actions → iDroid](https://github.com/assnssters/iDroid-On-Action/actions/workflows/idroid.yml) and choose **Run workflow**. Select the session length (default: 30 minutes) and maximum stream width (default: 540 pixels).
2. Open the **idroid** job. The startup step shows the firmware download and installation logs. A fresh runner downloads about 11 GB from Apple and prepares the filesystem before the viewer starts. This can take several minutes.
3. Follow the `https://….trycloudflare.com` link in **Live logs**. The first frame may show the boot logo while iOS finishes setting up. The session timer starts when the viewer responds through the tunnel.
4. The job streams `[iDroid]` and `[cloudflared]` logs in the background. Closing the GitHub tab leaves the job running. Use **Cancel workflow** to end it early.

> **Access:** Anyone with the URL can view and control the session. Keep the repository private, keep the link and logs private while the job runs, and avoid entering sensitive information.

## Remote display and input

The workflow adds a [pinned viewer](https://github.com/assnssters/iDroid/blob/61a49e0ba898e62bed8ea1d3f434f2481b75e562/docker/web-panel.py) and its WebSocket dependency to `ghcr.io/tiann/idroid:latest`. Docker checks the viewer's SHA-256 digest during the build. The upstream kernel, guest and firmware tools are unchanged.

- **WebSocket** in the status line means touch events can travel in order without waiting for a reply after each event. The viewer sends the current screen with the page when available and skips outdated frames when the connection falls behind.
- **MJPEG** means the browser fell back to a JPEG stream and HTTP controls. If gestures lag, check whether your network allows WebSocket connections, then reload the page.
- Choose **400 px** for limited bandwidth, **540 px** for everyday remote use or **720 px** for sharper text. This setting changes the transmitted image width. The guest keeps its original display resolution.

The workflow runs manually, one session at a time. The entire job counts toward your Actions usage. Each job has its own Docker volume (`idroid-data:/data`); the runner, volume and URL expire together when the job ends.
