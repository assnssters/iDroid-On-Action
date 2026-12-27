// SPDX-License-Identifier: GPL-3.0-or-later
package dev.idroid.panel;

import java.nio.file.Files;
import java.nio.file.Path;

/** Use iDroid's host-side installer, including its dpkg metadata and runtime helpers. */
final class StageSileo {
    public static void main(String[] args) throws Exception {
        Path archive = Path.of(args[0]);
        Path root = Path.of(args[1]);
        SileoBootstrap.installOrRefresh(() -> Files.newInputStream(archive), root.toFile(), true);
        Path jb = root.resolve("private/var/jb");
        if (!SileoBootstrap.isInstalled(root.toFile()) ||
                !Files.isExecutable(jb.resolve("Applications/Sileo.app/Sileo")) ||
                Files.mismatch(root.resolve("usr/libexec/idroid-pkgclient"),
                        jb.resolve("Applications/Sileo.app/giveMeRoot")) != -1 ||
                !Files.readString(jb.resolve("Library/dpkg/status")).contains("Package: org.coolstar.sileo\n")) {
            throw new IllegalStateException("Incomplete Sileo bootstrap");
        }
    }
}
