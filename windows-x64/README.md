# Build Infinity Windows x64

Read [SCOPE.md](SCOPE.md) for the selected compilation and integrity checks.
The [owner guide](INSTALL.txt) covers installation, updates and backup. Review
[compatibility](COMPATIBILITY.md) and [source provenance](SOURCE.md) before use.

Use a clean checkout of the Windows release commit on x86-64 Linux with glibc
2.39 or later, Python 3.12 and pip, dpkg-deb, Git, curl and standard GCC runtime
dependencies. From this folder run `bash build.sh`. It downloads pinned
tools to a local cache, compiles the launcher and setup and extracts setup
again to verify the packaged files. The installer, launcher, manifest,
checksums and reports are in out/. No application is launched.

The sources for Infinity-specific components missing from the base branch
are retained in the Windows release as Infinity-Windows-2103545-inputs.zip.
This is an unmodified allowlist of add-ons, splash and icons from the
signed QA payload. To recover it from the original Actions artifact, place the
verified 2103545 APK at cache/QA.apk and run the build without a cached ZIP.
The APK digest must match before the allowlist is read. Compare bundle.sha256
before using the resulting ZIP. Never upload the APK as a Windows dependency.

The dedicated action runs for Windows changes on infinity-windows-x64. It
has read-only source access. Publish the verified installer and reports to a
new Windows prerelease bound to the packaging SHA, leaving the default latest
release unchanged. The first build has Windows build number 1. Keep the
Windows launcher QA_BUILD, file versions, package name, release tag suffix
and channel number synchronized when releasing a new build. Publish the
channel increment only after the new download is available.

The Windows pipeline integrates a pinned prebuilt engine. It verifies inputs,
file content and installed payload hashes. Compression and packaging tools can
affect container bytes. Use the exact SHA256SUMS.txt from the chosen release.
