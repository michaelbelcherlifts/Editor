# What CapCut, Instagram Edits and the big editors do, against our library

Researched 29 Nov 2026 for Michael ("look into what CapCut and the Instagram Edits app allow you to do,
along with some of the best YouTubers"). Sources are mostly blogs that sell editing or rival tools, so the
feature lists are second-hand; nothing here was checked inside the apps.

## Instagram Edits (Meta, free, mobile)

- Timeline: multi-track, keyframes on text, stickers, overlays, cutouts and opacity; snap guides;
  project versions; storyboard with notes; templates with locked clips; saved text styles.
- Transitions: fades, swipes, zooms, spins, 3D rotations, **Zoom Ripple**, **Vertical Stretch**; 15 "In & Out"
  animations (iOS first) such as **Glitch Out**, **Particles In**, **Displace**.
- Effects: 25+ including **bounce**, **fisheye**, **blackout** (Jan 2026); opacity blending for text and
  stickers; AI green screen and cutouts; Restyle (AI re-skin, some countries); AI Animate for stills.
- Text: ~50 fonts (Simple, Bold, Handwritten); auto captions; **bilingual captions** (15 languages);
  **lyrics** from a library track; Cut Silences.
- Audio: licensed library, 400+ sound effects, ducking, voice enhance, auto beat markers.
- Insights inside the app: retention graph, skip rate, share rate, compare up to three reels.
- Sources: frameos.studio/blog/instagram-edits-app, arwriterai.com/en/blog/instagram-edits-app-update-2026/,
  posteverywhere.ai/blog/what-is-instagram-edits

## CapCut

- AI: auto captions (20+ languages), background removal, Smart Cut (silences), Auto Cut (highlights),
  **body tracking** (a sticker or label follows a person), scene detection, colour match, voice clone and
  dubbing, AI video and image generation on credits.
- Most-used effects: light sharpen, contrast and saturation, motion blur, vignette, glow on the payoff only,
  grain, background blur, light shake, one flash on a hit, speed ramps, keyframe punch-ins, teal and orange,
  light rays. Rule of thumb from the same source: one or two effects a video, glow, flash and shake for
  0.5 to 1.5 s, cut first, then text, then effects.
- Trending template types: speed ramps, text animations, motion tracking, **text behind the subject**.
- Sources: arwriterai.com/en/blog/capcut-ai-features-complete-guide-2026/,
  videowizardtools.com/capcut-effects-for-social-media-videos/

## Creator styles

- MrBeast: the goal in the first seconds, stakes repeated on screen, a timer or counter, bold captions, zooms,
  constant sound effects. He slowed down in 2024 (38 cuts in a minute in 2023 against 23 in 2024, Tubefilter).
  Mario Joos: retention follows how fast new information arrives, not how fast the cuts are.
- Alex Hormozi: talking head, word-by-word high-contrast captions in the middle, zoom in for emphasis and
  out for a new section, sound effects on key words (clock tick, crowd, a win hit).
- Ali Abdaal: a pain-point hook, examples, recap; paper-tear and letter-by-letter spin-in text, rotoscoped
  cut-outs, slow zooms on b-roll, bullet tips on screen, calm and bright.
- Johnny Harris (documentary): narration over archive, maps, old headlines and animated diagrams; quick
  through context, slow with low music on the reveal.
- Casey Neistat: jump cuts mid-sentence as the look.
- Sources: creatorssuite.ai/blog/youtube-editing-styles-explained, increditors.com (Hormozi, Abdaal,
  MrBeast guide), markstudios.com/blog/video-editing-styles

## What we already have

Speed ramps (`speed`), punch-ins (`bake.punch_in`, `docs/techniques/punch-ins.md`), shake on a hit, whip,
zoom and pixel transitions over a cut, 17 overlay wipes, text behind the person (`behind`), word-by-word
captions in a dozen styles, karaoke, counters and timers, silence and retake cutting (autopilot), auto
beat finding and cut snapping (`music`), sound effects placed on the frame, colour match from a reference
(`look-make`), the phone UI (Control Center, volume and brightness sliders), and fonts on every template
(`--set font=NAME`, any installed font or the embedded Montserrat, Anton, Inter, Bebas Neue, Pixelify
Sans, Press Start 2P).

## Gaps worth building (next arsenal rounds)

1. Done in round 50: spin, zoom ripple, vertical stretch (`transition --kind`). Done in round 54: 3D rotate
   and the In & Out set (`--kind flip`, `glitch`, `displace`, `particles`).
2. Done in round 50: fisheye, bounce (`fisheye`, `bounce`). Done in round 55: blackout, light rays (`blackout`, `light-rays`).
3. Done in round 51: lyric captions synced to the song (`lyric_captions`, `pixel_lyrics`, `lyrics-lrc`).
   Done in round 53: bilingual captions (`bilingual_captions`).
4. Done in round 52: a label that follows him (`follow_label`, `stylebrain follow-label`: tag, bubble, pixel).
5. Done in round 56: paper-tear and letter-by-letter spin-in text (`look paper`, `tear_in`, `spin_letters`,
   `flip_letters`). Done in round 57: a map route
   animation (`map_route`).
6. Done in round 49: eight more embedded fonts across simple, bold, handwritten, condensed, serif and mono,
   and `stylebrain fonts --sheet`.
