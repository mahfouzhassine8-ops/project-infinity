# Infinity 531 player appearance

The connected Fold reported 2103531 and a stopped media session. No new playback, profile edit, shutdown, signing, install or promotion was performed. The section-title changes remain a separate patch.

## Changes in the active unified skin

* VideoOSD.xml uses separate colors for the title bar, transport strip, volume panel and Playback drawer. Ten idle button textures get a 60/255 opacity multiplier. Volume, rotation and drawer close use the existing player row color. Play and Pause use the same theme-aware primary icon color as adjacent buttons so the white artwork remains legible on a light panel.
* IncludesVariables.xml adds two player-only fill variables using the original theme conditions and RGB colors, including the native light fallback. The player-only resting row on pure black uses 36/255 alpha. Shared palette variables, the timeline, icons, layout, lock, actions, button order, focus and transitions remain unchanged.

| Appearance | Original panel | Revised panel | Revised drawer |
|---|---:|---:|---:|
| Light | 91% | 72% | 75% |
| Dark | 89% | 67% | 72% |
| OLED black preference | 100% | 73% | 77% |

## Offline evidence

In the source archive, run `python3 infinity-2103531-player-translucency/verify_player.py /path/to/Infinity-2103531-QA.apk` with Python 3.11 or later and Git, without optimization. The test checked all 85 controls, the player color changes, signed-source hashes, and isolated application alongside the section headers. It passed. A model of primary text and glyphs over 256 neutral levels for each palette gave a minimum 4.55 to 1 contrast ratio across the selected fills. This is a compositing estimate. It does not cover every video, state or display.

| Active member | Signed SHA-256 | Patched SHA-256 |
|---|---|---|
| VideoOSD.xml | 980dce71fe4a9354d96302084969ccc3f3c28f160c0bdc5eaa10cd12fb87ad46 | 82c50fcae771e3ba3380dd6a7f59d197b9ba9de58bdeff0861c0707ce3992030 |
| IncludesVariables.xml | 9eef5e31311bca42caee796fd01c81be078a5722b21be20102447dd00a61fee9 | 17ad2c6154770ab338af0660a58aa83dae7b9daf2f28850f37cc96a3c6610082 |

The standalone HTML is an illustrative comparison using packaged control artwork. The three theme previews were checked at widths 402 and 1080 in headless Chromium. The mock omits playback and uses a cropped synthetic scene. Rendering on the actual Fold remains unverified.
