# altCensored for Kodi (`plugin.video.altcensored`)

Browse, search and play videos held by [altCensored](https://altcensored.com) in Kodi 19 or later.

- Latest, newest, popular and trending videos
- Latest, newest and popular channels, all or deleted only
- Public playlists and your own
- "Play all" for a playlist, or for one page of a channel's videos
- Search for videos, channels and playlists

## Install

1. Download the zip from the [FAQ](https://altcensored.com/about/#kodi).
2. In Kodi, turn on **Unknown sources**, then choose **Add-ons → Install from zip file**.
3. Create a free API key at [altcensored.com](https://altcensored.com) under **Settings → User** (needs an account).
4. Enter the key in the add-on's settings.

Each list page or played video costs one API credit. An account has 1,000 a month.

## Build

From the folder above this one:

    zip -r plugin.video.altcensored-VERSION.zip plugin.video.altcensored -x '*/.git/*' '*/.gitignore' '*__pycache__*'

The server side is the `/api/v1` API of [altCensored](https://github.com/altCensored/altcensored).

## Licence

GPL-3.0. See [LICENSE](LICENSE).
