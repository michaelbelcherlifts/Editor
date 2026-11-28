# Caption timing against speech

When a caption appears, how long it stays, and what happens between two.
Frames are at 30 fps.

## The rules that hold (subtitle standards)

Netflix's timed-text guide is the most exact public standard (its Subtitle
Timing Guidelines and General Requirements pages, read 28 Nov 2026):

| rule | number |
|---|---|
| a subtitle appears | on the first frame of the speech, or within 1 to 2 frames |
| it stays after the speech ends | at least half a second (15 frames at 30 fps) when nothing follows |
| shortest subtitle | five-sixths of a second (20 frames at 24 fps) |
| longest subtitle | 7 seconds |
| gap between two subtitles | 2 frames, or half a second or more; a gap of 3 to 11 frames is closed to 2 |
| near a cut | if speech starts within half a second after a cut, the subtitle starts on the cut; one ending within half a second before a cut is held to 2 frames before it |

Short-form captions break the minimum on purpose: two or three words at a time
change several times a second, which is the look. The rest carries over:
appear on the word, linger half a second after a line, and never leave a blank
of a few frames between two captions, which reads as a flicker.

## Measured (round 3, 28 Nov 2026): inconclusive

`data/technique-research/capsync.js` watches the caption band for white
pixels changing and compares each change with speech onsets. On Noah Anderson's
"Can I eat 5,000 calories in one day?" (one-word white captions at 67 to 69%),
white surf crossing the band made as many changes as the captions did, and the
voice over music gave four onsets a second. Captions landed on an onset no
more often than chance (30% against 39%). A cleaner measurement needs a Short
with a plain, dark background behind the captions, or reading the frames by
eye around each word.

## What the editor does

- `house_captions` shows each group from its first word's start (as the
  standard says), until the next group or half a second after its last word.
- New: a blank shorter than 0.4 s between two groups is closed, so the
  caption does not flicker off and on between quick lines, and a group is held
  at least 0.3 s unless the next one starts sooner
  (`looks.caption_windows`).
- New (round 4): caption changes sit on picture cuts. Autopilot's
  `place_captions` moves a caption's in-time onto a cut when the speech starts
  within half a second after it (with nothing said across the cut), and onto
  the cut when the word starts 1 or 2 frames before it
  (`autopilot.snap_to_cuts`). `house_captions` also takes `cuts`: a group
  still showing at a cut ends on the cut instead of lingering half a second
  over the next shot (once it has shown 0.3 s). A caption that changes a frame
  or two off a cut reads as a mistake; on the cut it reads as part of the edit.
  Speech that runs across a cut is left alone, so the words stay in sync.

## In the house pixel RPG look

The text box types on, so its "in-time" is the first letter. Start typing on
the first syllable (round 1 allows the box itself up to 3 frames early). Keep
the box up half a second after the line ends, and when two lines come within
0.4 s, turn the page instead of closing and reopening the box.

## Sources

- Netflix Timed Text Style Guide: Subtitle Timing Guidelines.
  https://partnerhelp.netflixstudios.com/hc/en-us/articles/360051554394
- Netflix Timed Text Style Guide: General Requirements.
  https://partnerhelp.netflixstudios.com/hc/en-us/articles/215758617
