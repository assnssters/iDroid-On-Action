# Prebuilt components

Compose and Actions use the [iDroid v0.14.1 release](https://github.com/tiann/iDroid/releases/tag/v0.14.1) and the [Docker port](https://github.com/assnssters/iDroid/tree/6fdff86df8cc21aed0cf1d1e76e1f0157b6cba8a). The preparation scripts verify each archive's SHA-256 before extraction. No archive contains guest firmware.

| Upstream component | SHA-256 |
| --- | --- |
| `ghcr.io/tiann/idroid` (Linux ARM64 manifest) | `ffe7651031f31c814cc27ab924d362965ea05995c702e3c3081f917cbb5ce432` |
| `iDroid-v0.14.1.apk` (assistant and Metal drivers) | `9ba070c3219b84fbe05c4b816082b4c075cf97fd69239fcdcf19f40a0f522732` |
| `iDroid-v0.12.0.apk` (standalone installer and package client) | `3990d036f47aebf5391faa9812a79b5ca5a536f70c7f93c8b4c9f528ff3fada8` |

## iOS Share lookup kernels

[`idroid-share-kernels.tar.gz`](idroid-share-kernels.tar.gz) now contains one static Linux ARM64 `ikernel` for both iOS package settings. The [preparation script](../scripts/prepare-kernel.sh) extracts it only for iOS. Other systems keep the image's kernel.

The phone-only Share change retains `lsd` and `pkd` lookup compatibility for no-operation `sandbox_check` queries. Internal profile and path checks retain the applied profile. The [previous UI results](../docs/ipa-share-validation.md) predate v0.14.1. The new binaries have not been boot-tested.

| File | SHA-256 |
| --- | --- |
| `ikernel` | `6b7983ab0dcd279025206b05a6620b666955fb8b38319087bade77054a56a944` |

The archive includes the complete build inputs, `source/share.patch` against [v0.14.1](https://github.com/tiann/iDroid/tree/98d6e2f2e02f0b9f2dd439477de68e1fd08344b9), host test sources, documentation, the GPL license, toolchain notices and CMake rebuild instructions. The patch is already applied. This build used GCC 15.2 on Linux.

## Sileo package helper

[`fwprep-sileo-arm64.tar.gz`](fwprep-sileo-arm64.tar.gz) supplies a separate Linux ARM64 helper for Sileo. The image's `fwprep` still handles firmware installation. The helper builds the verified Sileo 2.5.1 and Procursus archive and refreshes package launch jobs and tweak daemon filters in `job -packages`. Only the standalone guest installer and package client come from the [v0.12.0 APK](https://github.com/tiann/iDroid/releases/tag/v0.12.0).

| File | SHA-256 |
| --- | --- |
| `fwprep-sileo` | `aa48595a5eb72a65235353412bc88874cc63307d2570ab6cab2a80f2a43146a7` |

The [build script](https://github.com/assnssters/iDroid/blob/6fdff86df8cc21aed0cf1d1e76e1f0157b6cba8a/scripts/build-fwprep-sileo.sh) combines the release's `tools/fwprep` with [the Sileo handlers from df9f5722](https://github.com/tiann/iDroid/tree/df9f5722b460d08635acc0d4458911d15738fd2f/tools/fwprep). The archive includes the assembled Go source, module pins, dependency notices and rebuild instructions. Rebuild on ARM64 Linux with Go 1.26, a C compiler, patch and zlib headers. The [preparation script](../scripts/prepare-sileo.sh) downloads Sileo and Procursus separately.

## DNS bridges

[`idroid-dns-arm64e.tar.gz`](idroid-dns-arm64e.tar.gz) contains both unmodified guest binaries from [iDroid's Xcode 27.2 build](https://github.com/tiann/iDroid/actions/runs/52141004004). It includes the [corresponding source](https://github.com/tiann/iDroid/tree/e3aeb396eed1347de1facd94cec3c09043c2ce0e/guest/dns), entitlements, build script, checksums and GPL-3.0-or-later license. Extract the archive and follow its README to rebuild on macOS.

| File | SHA-256 |
| --- | --- |
| `idroid-dns` | `04eb8a60fba68eb0ba5088e6475b07a81383cd5e16819e826efac730f00e8c62` |
| `idroid-dns-mac` | `e211c68e2b0f8df534abc74647f51028c4ff1c0d26e4b20ecd0fd8eae04cd908` |

## Linux ARM64 graphics service

[`linux-arm64.tar.gz`](linux-arm64.tar.gz) provides the headless Vulkan service for all six guests. It is optional on iOS and iPadOS and required on the other systems. The service runs on the Ubuntu ARM64 host. Docker connects to its Unix socket, and the viewer receives frames through the panel link. The workflow installs Mesa from Ubuntu when needed.

The [shared staging script](../scripts/stage-graphics.sh) extracts one Metal driver from the [verified v0.14.1 APK](../scripts/prepare-apk.sh): `assets/gpu` for iOS and iPadOS, `assets/gpu-mac` for macOS or `assets/gpu-watch` for watchOS, tvOS and HomeView. For tvOS and HomeView, `fwprep tv-graphics` adapts the Watch driver before boot.

| File | SHA-256 |
| --- | --- |
| `gpu-host` | `c518818ed0af650495b81bce13ca820aeece2751453efd7e7fe3830bd8d70887` |
| `libreims_vgpu.so` | `e6822707f937d3fb8a3982e67c9dba67836d715f3d40da8485ee7244be72d24e` |
| `reims-vgpu-compile` | `7838eceea3fdcfc553be6509f59d2ac70dd0df953edc25890d3151af5032e200` |

### Corresponding source and rebuild

- [iDroid Linux host and headers](https://github.com/assnssters/iDroid/tree/6fdff86df8cc21aed0cf1d1e76e1f0157b6cba8a/gpu/host), GPL-3.0-or-later. The Linux host uses panel output. Native window color handling remains Android-only.
- [reims-vgpu](https://github.com/steelbrain/reims-vgpu/tree/54088c083375e137b27a1cc341d1333e0948c391) and [metal2vulkan](https://github.com/steelbrain/metal2vulkan/tree/9d1c797cecca18753654ff53e7e088c65bd083f1), each GPL-2.0-or-later OR LGPL-3.0-or-later, with [iDroid's patches](https://github.com/assnssters/iDroid/tree/6fdff86df8cc21aed0cf1d1e76e1f0157b6cba8a/gpu/patches). The source preparation script fetches both pinned commits and applies their patches.
- The archive includes the Linux host source, build scripts, GPU patch series, `sources.lock`, `Cargo.lock`, license notices and Rust library copyright information. The binaries are provided without warranty.

On Ubuntu 24.04 ARM64, install rustup and the dependencies listed in the [Linux build instructions](https://github.com/assnssters/iDroid/blob/6fdff86df8cc21aed0cf1d1e76e1f0157b6cba8a/docker/README.md#experimental-headless-graphics). The build uses Clang and Rust `nightly-2026-11-03`.

```sh
git clone --branch docker/mobile-controls https://github.com/assnssters/iDroid.git
cd iDroid
git checkout --detach 6fdff86df8cc21aed0cf1d1e76e1f0157b6cba8a
scripts/gpu-sources.sh reims-vgpu metal2vulkan
scripts/build-gpu-linux.sh
ls build/gpu/linux/
```
