---
name: social-posts
description: Use when Michael wants stills for Instagram or YouTube, such as "make a carousel from this reel", "edit this photo for my feed", "make a cover", "thumbnail options", "what should I post on my story" or "turn this video into posts".
---

# Photos, carousels, covers and stories

Stills are drawn as HTML and saved as one screenshot, so text matches his
video captions (heavy white type, black edge, yellow accent). Words wrapped in
`*stars*` get the accent colour. Photos and video frames are cropped with
ffmpeg and can take a colour look from `library/looks/`, so posts match his
graded reels. Nothing posts anything (rule: never auto-post).

`library/social/brand.json` holds his handle, site and colours.
`uv run stylebrain social sizes` lists sizes and where text must stay.

## Story first

The same rule as the reels: slide one is the hook, a promise the rest pays
off. One idea per slide. The last slide asks for one thing. Not every post
asks for coaching: coaching goes in stories, after a reel has shown value.

## One reel in, a package out

```
uv run stylebrain social package REEL.mp4 --transcript REEL.json --name NAME \
  --title "Stop *flaring* your elbows" [--hook "..."] [--topic bench] \
  [--cta follow|save|send|comment|coaching] [--look NAME] [--thumbnail]
```

Writes `library/social/NAME/` (not committed): `carousel.json` and slides,
three covers (each with a `_grid` crop showing what the profile grid shows),
three stories with sticker drafts, overview images, and `package.json`, which
the content calendar reads (`stylebrain social-import`, W11).

The first carousel is made of the words he said. Do not hand that over as is:

1. Read `carousel.json`. Rewrite each slide: the hook as a promise of 14 words
   or fewer, each idea in 35 words or fewer (shorter is better), accent one or
   two key words.
2. Re-render: `uv run stylebrain social carousel library/social/NAME/carousel.json --out library/social/NAME/carousel`.
3. Look at `overview.jpg` and any slide flagged with a problem. A "too many
   words" or "outside the safe zone" problem must be fixed before he sees it.
4. Rewrite the story drafts in `stories.json` the same way, with his voice
   (powerlifting humour is welcome). Re-render with `social stories`.
5. Show him the overview images and let him pick the cover.

## Single pieces

- Photo: `social photo IMG.jpg|REEL.mp4@12.5 --out OUT.jpg --size portrait|square|story|thumbnail [--look NAME] [--text "..."] [--place top|middle|bottom] [--focus 0.5,0.3]`
- Carousel draft from a transcript: `social carousel-draft --transcript T.json [--video REEL.mp4] --out plan.json`
- Carousel from his photos: write `plan.json` by hand, `{"slides": [{"kind": "hook"|"idea"|"cta", "text": "...", "image": "photo.jpg"}]}`, then `social carousel plan.json --out DIR`.
- Covers: `social covers REEL.mp4 --title "..." --out DIR [--at 3.2,8.0] [--thumbnail]`. A title is 7 words or fewer; decide it with the reel's hook.
- Stories: `social stories --hook "..." [--video REEL.mp4] [--topic ...] [--cta coaching] --out DIR`.

Frames from video are taken at the sharpest moment near the time asked for,
so a lift is not caught mid-blur. Sizes: portrait 1080x1350, square
1080x1080, story and cover 1080x1920, thumbnail 1280x720.

## A creature or character behind him (`summon`)

Michael wants carousel photos with a big character with him, like the viral edits of a glowing creature on a
street, but in the house pixel look. Real creatures only, never made up: give them by name and they are
downloaded. Any other character (anime, heroes) comes from an image file or web address he picks; a flat
background is keyed out. Read `docs/creature-photos.md` (where they go and why) first.

```
uv run stylebrain summon PHOTO.jpg dex:gengar --options 3 --out DIR     # three takes to pick from + overview.jpg
uv run stylebrain summon PHOTO.jpg dex:pikachu --out OUT.jpg            # 0.4 m: sits on his shoulder
uv run stylebrain summon PHOTO.jpg dex:lucario --pose back --out OUT.jpg   # beside him, seen from behind
uv run stylebrain summon-pose PHOTO.jpg --out DIR                      # a creature that answers your pose, in your look
uv run stylebrain summon-pick PHOTO.jpg                                 # which real creatures suit its colours
uv run stylebrain summon PHOTO.jpg auto --stage pop --out OUT.jpg       # the top colour pick, room calmed
uv run stylebrain summon PHOTO.jpg dex:lapras dex:piplup --together --out OUT.jpg   # one big behind, one small at his feet
```

- Where it goes comes from its real size and kind (`--place auto`): shoulder, ground (at his feet), beside,
  behind, sky. It never shows on both sides of him (that read as "cutting through my body") and its head is
  never hidden or cut by the frame.
- Poses (`--pose`): art, home (3D render), front, back, gba, dp, bw, showdown, showdown-back, shiny. With no
  pose it tries art and home and keeps the better fit. Names come from the open PokeAPI index; a typo lists
  close names. Downloads cache in `library/creatures/`.
- Pixel look: every creature on the same pixel grid (`--pixel`, default photo width / 120), `--colours 18`,
  `--raw` keeps the art as is.
- Pin anything: `--side`, `--height` (times his), `--my-height`, `--lift`, `--offset`, `--flip`.
- Light: aura, colour spill on the room and ground, contact shadow, rim light on his near edge, pixel sparks,
  all scaled to the creature's size. `--glow #rrggbb`, `--glow-amount 0..2`, `--sparks N`.
- Background: `--background keep|pixel|route|night-city|cave|sunset|IMAGE` (`--block` sets the pixel size).
- He is cut out with MediaPipe (`uv sync --extra people`) or `--mask`. Other people in the photo stay in
  front too.
- Pick photos with room beside him. Look at every take before showing him: a pose that fills the frame
  leaves no good spot.
- No text is put on screen, so the franchise name never appears. Characters are other people's art:
  fine for his personal posts, never for paid or brand posts (ask him first).
- Then crop to a post size with `social photo OUT.jpg --size portrait`.
