# Compose graphics exit 132 on an ARM64 VM

## Reported evidence

The graphics host created pipelines and logged `the display holds context 2`, then
the `graphics` service exited with code 132 (conventionally 128 + SIGILL). The guest
subsequently reported `the GPU's host ... is gone (errno 111)` and the viewer stayed
black at 0 FPS. Socket refusals after the exit are consequences, not the original
failure.

The host reports **Neoverse-V2**, with NEON and half-precision features but **no
SVE/SVE2 in its kernel-visible CPU flags**. The supplied kernel log did not include
a fault PC, instruction or stack. CPU-placement/priority notices and suspended
processes being idle-exited are not evidence of this illegal-instruction fault.

## Targeted compatibility change

Mesa upstream commit
[`65b4a553b3f54f62f0732c7c249a8da56d3b27fa`](https://gitlab.freedesktop.org/mesa/mesa/-/commit/65b4a553b3f54f62f0732c7c249a8da56d3b27fa),
**gallivm: Query host CPU features on aarch64 too**, fixes a matching class of bug:
the AArch64 JIT selected features from the CPU name without querying the features
actually available to the process. The upstream report concerns Cortex-X3 without
SVE, not this specific Neoverse-V2 host.

The Compose graphics image now builds headless Lavapipe from the official
[Mesa 25.0.7 source](https://archive.mesa3d.org/mesa-25.0.7.tar.xz), with the two
upstream AArch64 conditional changes backported and shared LLVM 18. Source SHA-256,
published in the [release notes](https://docs.mesa3d.org/relnotes/25.0.7.html):

```text
592272df3cf01e85e7db300c449df5061092574d099da275d19e97ef0510f8a6
```

`VK_DRIVER_FILES` selects only this Lavapipe ICD. No invented LLVM CPU override,
CPU-model spoofing, hard-coded SVE feature, silent CPU-compositor fallback or GPU
restart loop is used. The original Mesa source archive, copyright/license notices,
applied patch and build recipe are included under `/usr/share/doc/idroid/mesa/` in
the graphics image. The source and toolchain are downloaded/built only when building
that image; normal startup performs no network or guest probe.

The pinned iOS image, kernel, full-vGPU guest arguments, Sileo, tweaks, persistent
data volume and Actions workflow remain unchanged. Unlike Actions, Compose uses
this locally backported Lavapipe driver in its graphics service.

## Status and applying the change

**This is a source-backed mitigation, not a confirmed diagnosis or verified fix on
the reported host.** No image build, runtime test, guest boot or production restart
was performed for this change. Without a fault PC or stack, a different illegal
instruction in the host/library remains possible. The earlier guest-side
`backboardd` Metal-context assertion is a separate, unresolved report.

On the user's machine, from the repository directory:

```sh
git pull --ff-only
docker compose up -d --build --force-recreate
docker compose logs -f graphics idroid
```

This explicitly recreates the services once and preserves the named data volume.
The first graphics build takes longer because it compiles Lavapipe (three build
jobs). Do not run `down -v` or restart only the GPU in an attempt to recover the
old guest's lost graphics contexts.
