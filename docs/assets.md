# The media asset library

Michael, 7 Dec 2026: "I also want a way to organize all of the stills that we accumulate over time ... So that way
we're not continuously scraping the internet for these photos and videos. We should also have something for B-roll,
different types of B-roll ... This also goes for trending sounds and then also songs ... these should have like a last
used along with what videos used them and how they were used in the video. This goes for background videos as well."

Everything gathered for a video is filed once and looked up before anything is downloaded again. The dashboard's
**Media library** page shows it; the **Effects** page shows the effects side of the same use log.

## The rule for every editing thread

1. **Look first.** Before searching the web for a photo, a clip, a background or a sound:
   `uv run stylebrain asset-find WORDS [--kind still|broll|background|sound] [--type T] [--unused]`. Songs: `song-list`.
2. **File what you download, the same turn.** `uv run stylebrain asset-add FILE --kind still --type lifter --title "..."
   --people "Name" --tags a,b --url WHERE_FROM --video VIDEO`. A link with no file (a trending sound, a song) is
   `asset-add --kind sound --title "..." --url LINK`; a song is `song-add LINK`.
3. **Log every use when the video is finished.** `uv run stylebrain asset-use ID VIDEO --how "one line: how it was
   used" [--at SECONDS]`. The id is an asset (`st-`, `br-`, `bg-`, `snd-`), a song (`s-`), an effect from the arsenal
   (its id), or `fx:NAME` for an effect made by hand for that one video.
4. A whole finished video at once: write a manifest and `uv run stylebrain asset-import MANIFEST.json`.

## Where it lives

`library/assets/` in the working folder (not committed):

| Path | Holds |
|---|---|
| `index.json` | one row per asset: id, kind, type, title, tags, people, file, source link, where the file is (`on`), size |
| `uses.json` | the use log: asset, song or effect id, video, date, how, seconds into the video |
| `stills/<type>/` | photos, stickers, screenshots (`lifter`, `shoe`, `sticker`, `hook-card`, ...) |
| `broll/<type>/` | B-roll clips by type (`gym`, `food`, `city`, ...) |
| `backgrounds/<type>/` | background videos (`minecraft`, `scenery`, ...) |
| `sounds/<type>/` | trending sounds and sound clips (often only a link) |
| `thumbs/` | a small picture of each still and clip, for the dashboard |

Songs stay in the song library (`library/songs/`, links downloaded when an edit uses one); the use log covers them
under their `s-` ids. Types are free words: use the one already there when it fits (`asset-check` lists the counts).

The same file added twice is one asset (matched by its contents), and its tags and people are merged.

## Two computers

The original files stay on the computer that filed them (`on: mac` or `pc`). The index, the use log and the thumbnails
are small: `asset-export bundle.json` on one computer and `asset-merge bundle.json` on the other bring the lists
together. An asset whose file is on the other computer shows as "file on the mac"; adding the same file here makes it
held on both. `asset-thumbs` then fetches a picture for each such asset from its source link (a still's own
link, a YouTube video's cover), so the page is not blank on the computer that lacks the files. The bundle carries the
songs that have uses too.

## A manifest

```json
{"video": "height-boosters", "date": "2026-12-07", "computer": "mac",
 "assets": [{"kind": "still", "type": "shoe", "title": "Height booster shoes", "file": "/abs/path/shoe.png",
             "url": "https://...", "tags": ["shoes"], "people": [], "how": "popped up beside the chart", "at": 12.5},
            {"kind": "song", "title": "Moog City", "url": "https://youtu.be/...", "how": "first third, under the voice"}],
 "effects": [{"id": "tr-band-slice", "how": "on the cut into the punchline", "at": 20.0},
             {"id": "Pixel typing captions", "how": "every caption"}]}
```

A file that is on this computer is copied in. One that is not is kept as a row that says where it is. `"how":
"downloaded, not used"` files the asset without a use. An effect id the arsenal does not know becomes `fx:its-name`.

## Research runs

The dashboard's **Research** page shows when each research stream last ran. A stream writes one line when a run ends:
`uv run stylebrain research-log STREAM "what it found" [--finding "..."] [--video IDEA_ID] [--report NAME]` with
STREAM one of `burner` (the Instagram auto-scroller), `growth`, `technique`, `effects`. Runs from before the log are
read from the trend reports in `library/trends/`, the round commits in the repository, and the days research added
ideas to the plan. `research-runs` prints the same list.
