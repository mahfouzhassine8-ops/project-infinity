# Infinity Windows x64 1.0.0 QA 1

The Windows build starts at `fcc3e4ccf6a3e112b2772dfa7cf67c81c9e07243` on
`infinity-windows-x64`. The installed Infinity.build and release binding record
the exact Windows packaging commit. The Windows branch's daily watcher listed
2103520. The newer payload came from the signed QA artifact below.

## Android source inventory, read only

* [QA run 49455169668, artifact 16839178711](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49455169668/artifacts/16839178711) is labelled Infinity543. Its signed receipt identifies **2103545**, generation 130. ZIP SHA-256 `2d7534ede03ad4d1eaa8b32706abf3aec42e50cfd53aa35108e3c58ae4033c8c`. APK SHA-256 `9022023971ec2546e2c46e1c58b47f5004311709bb6575c441edbf94e2084c55`.
* Infinity `2103545.infinity.startup514.1` and chooser `2103545.chooser_shell.startup514.1` source `e2d98e2bbb0c2f30c3c1197b398158950de8af18`. Signing source `0b8fcdbe0661c1da701f18dc7650159d2a25c4ef`. The recorded Android certificate digest is `d7adeb68e9341596a02bd3262b737a0f45fc6e771ed7e60285437e833b58c6d7`. The original [QA receipts](https://github.com/mahfouzhassine8-ops/project-infinity/tree/7bffbedc98492b355fdce33988695104e6b7352d/repairs/infinity-2103543-close-overlap/qa-evidence) also identify recovery 2103546, SHA-256 `a9ed2c8cabb0401bf35567e40fb31d4771e5d79bca9c6bdde1a7b94b244f4add`, source `2609d2b73f6af005ad4b15a7deea39635601f84d`. Recovery was not used as QA.
* Native Android source `9b303d91f954399dff1270994c30cb53315e6236`, run 49451383459, source map SHA-256 `3a26571336ed4d4fd8dc7ca2acc280d7e7336b083f6ee1d56dff38a1b9f7f063`, ARM64 libkodi.so SHA-256 `120761a70e4e8c478d317f50491e5deac0f6f2467f1d18dc0af04ffe3c1aab92`. Kodi 21.3 Omega with Android modifications, Python 3.11.7 and xbmc.python 3.0.1.
* The 48 ARM64 libraries include Kodi, Ambient, Cast remux, crash capture, C++ runtime, DVD, AirPlay, imaging and Cryptodome. Java activities, JNI, the Android manifest, chooser, DEX, signatures, Android libraries, checkpoints and user data are outside the selected Windows runtime. The build reads only enumerated add-on and media paths. It does not change Android or package Cobra. The launcher icon is a Windows ICO conversion of Infinity's assets/media/icon256x256.png.

## Windows source and third parties

[Team Kodi 21.3 Omega source](https://github.com/xbmc/xbmc/tree/a3a448d26b8d560a65655dab2cd122994dc4e146)
under GPL-2.0-or-later, including its LICENSES directory and Windows build instructions.
[Official x64 installer](https://mirrors.kodi.tv/releases/windows/win64/kodi-21.3-Omega-x64.exe)
SHA-256 `2c46c2bd60b38bb60eb0a5e3468bfd43e9235521eae2910b8c81455e46335c5c`
matches the published .sha256. Its unmodified Windows engine is packaged as
InfinityEngine.bin. Its Visual C++ x64 prerequisite is included in setup.
The launcher is compiled from Infinity.c with MinGW-w64 GCC 14.2.0.
NSIS 3.11 compiles the x64 Unicode setup. See tools.lock, addons.lock.json,
COMPONENTS.json, the individual addon.xml files and bundled license files.
TMDb Helper, infotagger and jurialmunkey are pinned to
`jurialmunkey/repository.jurialmunkey@b9c373b70c24517343f1a762ea7b5f8351d8cd04`.
All other downloaded add-ons are pinned to the Kodi Omega mirror. No Windows
signing certificate was supplied. No Android key is used.
