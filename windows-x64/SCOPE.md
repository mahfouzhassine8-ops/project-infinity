# Windows x64 QA 1 • selected checks

This build starts from infinity-windows-x64 at fcc3e4ccf6a3e112b2772dfa7cf67c81c9e07243.
The Windows-only change is native launcher compilation, integration of Kodi
21.3 x64 with the Infinity resources from signed QA 2103545, Windows input,
layout and Python adaptations, isolated portable data and a user installer.

The selected checks are SHA-256 pinning of source packages and tools, compilation
of the native launcher and resource bundle, add-on dependency and Python 3.8
syntax checks, XML and controller mapping checks, verification of PE machine,
imports, bundled core identity, signature status and package file lists, NSIS
compilation and extraction with byte comparison against staged files, and
downloaded release checksum comparison. No application or Android verification,
runtime, shutdown, reopening, device installation or behavioral tests selected.
The owner performs physical Windows acceptance.
