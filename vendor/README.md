# Prebuilt components

The preparation scripts verify archive SHA-256 values before extracting binaries. None of the archives contains Apple firmware.

## iOS Share lookup kernels

[`idroid-share-kernels.tar.gz`](idroid-share-kernels.tar.gz) contains static Linux ARM64 `ikernel` builds for the two pinned iOS images. The [selection script](../scripts/prepare-kernel.sh) uses the standard build normally and the Sileo build only when Sileo is selected. Other guest systems keep the image's original kernel.

Both builds let `lsd` authorize `pkd` and let `pkd` pass its own cached LaunchServices map/unredaction gate, preserving the existing `locationd` compatibility. An explicit query flag limits this answer to no-operation `sandbox_check` on the phone; internal profile-vault checks retain the applied profile. This is not general sandbox-policy emulation. Path checks, POSIX UIDs, entitlements and launchd jobs remain unchanged. No send/receive voucher experiment is included. The image's `fwprep` and the v0.12.0 signed assistant/installer remain unchanged. [E2E results](../docs/ipa-share-validation.md) cover full Share, Cancel, Install and Open on both CPU images and standard vGPU. The experimental vGPU + Sileo test stalled before Share and is not a pass.

| File | SHA-256 |
| --- | --- |
| `ikernel-standard` | `6e497c7c75da9a8e1e7429700b40d7f79383451ec9c7b495956280a0782c870f` |
| `ikernel-sileo` | `99c405aabda45e220066faac088fe77118a6c4bcd4ae60aee654c59a04758de6` |

The archive includes complete kernel build sources, a separate applied patch for each variant, query-scope and native host tests, `docs/share-launchservices.md`, GPL-3.0 license, toolchain notices and rebuild instructions. Standard source is [ebe84c32](https://github.com/assnssters/iDroid/tree/ebe84c3238fdfadeff7a15046a05d16907e0330a); Sileo source is [df9f5722](https://github.com/assnssters/iDroid/tree/df9f5722b460d08635acc0d4458911d15738fd2f), each with its bundled patch. Both were cross-built with GCC 15.2 and CMake on Linux. No image build or compilation is added to session startup.

Both variants were rebuilt from the bundled sources in another directory. The stripped executables differ only in the 20-byte GNU build ID, which the linker calculated before stripping path-dependent debug information; all other bytes match. This is not a byte-for-byte reproducible build claim.

## DNS bridges

[`idroid-dns-arm64e.tar.gz`](idroid-dns-arm64e.tar.gz) contains both unmodified guest binaries from [iDroid's Xcode 27.2 build](https://github.com/tiann/iDroid/actions/runs/52141004004). It includes the [corresponding source](https://github.com/tiann/iDroid/tree/e3aeb396eed1347de1facd94cec3c09043c2ce0e/guest/dns), entitlements, build script, checksums and GPL-3.0-or-later license. Extract the archive and follow its README to rebuild on macOS.

| File | SHA-256 |
| --- | --- |
| `idroid-dns` | `04eb8a60fba68eb0ba5088e6475b07a81383cd5e16819e826efac730f00e8c62` |
| `idroid-dns-mac` | `e211c68e2b0f8df534abc74647f51028c4ff1c0d26e4b20ecd0fd8eae04cd908` |

## Linux ARM64 graphics service

[`linux-arm64.tar.gz`](linux-arm64.tar.gz) provides the headless Vulkan service for all six guests. It is optional on iOS and iPadOS and required on the other systems. The service runs on the Ubuntu ARM64 host. Docker connects to its Unix socket, and the viewer receives frames through the panel link. The workflow installs Mesa from Ubuntu when needed.

The [graphics script](../scripts/prepare-graphics.sh) extracts one Metal driver from the verified [iDroid v0.13.0 APK](https://github.com/tiann/iDroid/releases/tag/v0.13.0): `assets/gpu` for iOS and iPadOS, `assets/gpu-mac` for macOS or `assets/gpu-watch` for watchOS, tvOS and HomeView. For tvOS and HomeView, `fwprep tv-graphics` adapts the Watch driver before boot.

| File | SHA-256 |
| --- | --- |
| `gpu-host` | `660435fe924c1f9c80f3552bf515d2e5558d90d6bb4fcbefc328b20126dc7efb` |
| `libreims_vgpu.so` | `8ddc891fe989f2809f11a9bac600a659b340811d38fd46bbde38b0f1f3b0aa38` |
| `reims-vgpu-compile` | `3ab48df42e000e78f7337f9ce267f027ac298143143641115cb53d3df7d2ba6f` |

### Corresponding source and rebuild

- [iDroid Linux host and headers](https://github.com/assnssters/iDroid/tree/904985fb2d7ee607596ca559967994eef4b48a55/gpu/host), GPL-3.0-or-later. The Linux build uses panel output and omits the Android window presenter.
- [reims-vgpu](https://github.com/steelbrain/reims-vgpu/tree/3b899cbdf39314775630789ea9969b660c89e82a) and [metal2vulkan](https://github.com/steelbrain/metal2vulkan/tree/2d78d33a4aeacb7a25ba39c3d42dea265a008d6a), each GPL-2.0-or-later OR LGPL-3.0-or-later, with [iDroid's patches](https://github.com/assnssters/iDroid/tree/904985fb2d7ee607596ca559967994eef4b48a55/gpu/patches). The source preparation script fetches the pinned commits and applies the patches. Cargo resolves the patched local dependency and the crates in `Cargo.lock`.
- The archive's `licenses/` directory contains the project licenses, dependency notices, Rust library copyright information and `sources.lock`. The binaries are provided without warranty.

On an Ubuntu 24.04 ARM64 machine, install rustup and the dependencies listed in the [Linux build instructions](https://github.com/assnssters/iDroid/blob/904985fb2d7ee607596ca559967994eef4b48a55/docker/README.md#experimental-headless-graphics). The build uses Clang and Rust `nightly-2026-11-03`.

```sh
git clone --branch docker/mobile-controls https://github.com/assnssters/iDroid.git
cd iDroid
git checkout --detach 904985fb2d7ee607596ca559967994eef4b48a55
scripts/gpu-sources.sh reims-vgpu metal2vulkan
scripts/build-gpu-linux.sh
ls build/gpu/linux/
```
