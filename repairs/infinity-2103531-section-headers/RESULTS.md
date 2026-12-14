# Infinity 531 · Browser titles

The current header in unified/MyVideoNav.xml at lines 1114–1116 uses the literal VIDEOS. Its second line uses InfinityResumeDirectoryTitle, defined in unified/Variables.xml at lines 3–6. That value is the Command Center category when available and the current directory label otherwise. Several different sections therefore show the same title. The Home menu at unified/Home.xml control 9000 has 13 destinations. Eight open the video browser. Music, Add-ons, TV Guide, Infinity settings and Favourites open different windows.

## Fold observations before the change

* The Infinity Movies and Infinity TV directories both showed VIDEOS, with Infinity Movies or Infinity TV Shows below. The lists already carried their own names. Movies and TV Shows use different Umbrella actions.
* The Sports shortcut requested SportHD, which was absent from both the signed bundle and the visible add-on directory. The log recorded a failed request for plugin.video.sporthdme. The prompt was dismissed without installing. The browser then showed the generic video root with Files, Playlists and Video add-ons. That screen is genuinely the video root. A heading change cannot supply the missing provider.
* The selected movie under Movies → Continue Watching resumed at 94.74 seconds from a 1:35 offer. The player paused at 116.991 seconds. After Stop and reselection, Infinity offered 1:55. This result is for one saved movie in the running session. No restart, other record, or cross-device persistence test was performed.

## Source change

Only the active unified skin resolution changes. Apply headers.patch from the root of an extracted 531 source tree. The two new display parameters read the active directory path, so moving the Home highlight cannot change the title of an already open browser. For Umbrella only the action and parameter boundary are matched. Display names with plus signs are not used as Kodi boolean expressions.

| Home section | Proposed main line | Proposed second line |
| --- | --- | --- |
| Movies | MOVIES | Discover |
| TV Shows | TV SHOWS | Discover |
| Sports | SPORTS | Current folder name, when SportHD actually opens |
| Trakt Movies | TRAKT MOVIES | My Trakt library |
| Trakt TV | TRAKT TV | My Trakt library |
| Infinity Movies | INFINITY MOVIES | My library |
| Infinity TV | INFINITY TV | My library |
| Arcade | ARCADE | Current folder name |

The library and custom-list subfolders keep their precise existing categories under INFINITY. Other folders keep their original title and caption. The lower directory labels, controls, Home links, provider code, playback, settings, theme and database code are unchanged.

## Verification

Run `python3 verify_headers.py /path/to/Infinity-2103531-QA.apk` with Python 3.11 or newer and Git. The selected check passed on the signed input for 8 video shortcuts, optional root slashes, 6 nested library routes, 10 unrelated or lookalike paths and changing sections. It required that all prior variables were byte identical, the header changed only its two label parameters and the other 5 Home shortcuts used other windows. These were offline checks of the proposed XML. The Fold observations above were made on the original installed build. No replacement APK, skin installation or promotion was performed.
