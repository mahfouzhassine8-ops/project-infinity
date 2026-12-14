# Fold installation of Infinity 2103537

The Fold showed provider-prefixed headings in the Trakt Movies and Trakt TV Home panels on 535. Those are separate from the Movies and TV Shows directory title rows. Four replacements inside the active unified Home menu remove only the prefix. Actual provider tiles retain their names. The equivalent Infinity library items share section IDs with Trakt and use a different hubsource. Their text and all Home actions are unchanged.

The installed 535 digest matched before update, and no Infinity process was observed immediately before starting the installer. The candidate in Windows Downloads matched the original-signed QA digest. Android reported success for the in-place USB update, with the same app ID and first install time. Android reported version 2103537 after installation. A fresh SHA-256 read of the installed APK matched 00d3108b9a618c71c8a11a3694d9c36aa3d73c41edbec01297605d8479140201. The Continue Playing file identity, length and modification time remained unchanged. No history or settings were written by the installer script.

A separate read of the installed APK on the Fold confirmed skin 1.0.5.281. The installed Home.xml SHA-256 was 25178a1b94d78e53f0df74fcf74e07831471513300728bac53a2af27c2c2beae. Parsing the installed Trakt items gave these properties.

| Home tab | Top | Lower |
| --- | --- | --- |
| Trakt Movies | Trakt Watchlist | Collection |
| Trakt TV | Next Episodes | Progress Shows |

Movies, TV Shows, Infinity Movies and Infinity TV directory captions were visually checked on the Fold on 535. Those directory files are unchanged on 537. Sports opened SportHD on 533 and the same header code is retained. The four provider-prefixed Home labels are the only visible change in 537. The Trakt TV directory failure observed on 535 remains a separate unresolved issue. A failed request reached the generic Videos root. No cause or account change is inferred.

The forward recovery 2103538 targets the 535 interface with forward version metadata. It was not installed. No release acceptance, account or provider change, playback, shutdown test or data reset was part of this last update.

The cover screen was locked during the final 537 checks. The four new headings were verified in the installed file only. Visual verification of them on 537, the inner screen, the player, and other theme modes remains pending.
