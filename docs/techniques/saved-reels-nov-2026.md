# Saved reels, Nov 2026: transitions, sound pairings, type and hook questions

Michael saved 23 reels to study (editing tutorials, gym montages and creator advice). Each was
studied from frame sheets (one frame per 0.5 s, or per second over 40 s), a word-timed transcript
and a scene-cut count. The private breakdown, reel by reel, sits beside the reels
(`my-reels/study-dm/BREAKDOWN.md`, not committed). This note keeps what is new to the editor and
how to use it. Numbers come from single reels unless it says otherwise.

## Transitions that use the footage

| entry | what it is | from | how |
|---|---|---|---|
| `cut-maskflash` (round 58, already on main) | the room flashes white into the cut while he stays | ramrylie (Resolve tutorial), celfstudies | `stylebrain transition --at T --kind maskflash` |
| `tr-band-slice` | horizontal bands slide sideways in turn, furthest next to the cut (no colour split, unlike `glitch`) | ishaanthakurr, the band break in anderson.taii's film burn | `stylebrain transition --at T --kind slice --frames 2` |
| `cut-lens-blackout` | hand over the lens (or a body past it), cut on the black frames | anderson.taii | `stylebrain cover-find CLIP` lists the dark runs; cut in the middle of one |
| `tr-camera-flash` | one near-white frame that drops away in 0.2 s | anderson.taii, shotbysob | overlay template `wipe` kind `flash`, 0.2 s |
| `cut-ghost-stack` | his pose in colour, grey ghosts of other poses fade in above and below (0.8 s), then a three-up colour panel | ishaanthakurr (physique) | `stylebrain ghost-stack CLIP --start A --end B --out g.mp4` (`--other` twice, `--colour` for the panel) |

Timing measured at 12 to 24 frames a second on anderson.taii's "top five transitions" (each one
closes the clip that names it): the film burn is an orange flare of about 0.5 s whose middle breaks
into offset bands; the camera flash is one white frame and about 0.3 s of decay; the blackout is
about 0.35 s of black; the whip pan about 0.5 s of blur. His "mask glitch" is not built: the next
shot's subject (the CN Tower), cut out by a mask, blinks over the outgoing shot on alternate frames
(white silhouette, then in colour) for about 4 frames at 24 fps before the cut. It needs an object
mask of the incoming shot, which the editor does not have yet. Film burn and whip pan were already
here (`tr-burn`, `cut-whip`).

ramrylie builds the mask flash in Resolve: flash points on the song's beats, a Magic Mask on each
thing to flash (he does the buildings), matte blur 1.1, exposure pushed to the top with an invert
for extra glow. The editor's `maskflash` (round 58) uses the person matte the other way round: the
room goes white and he stays. Put the cut on a beat (`music-beats`) and it lands the same way. The
dream glow is `stylebrain dream` (round 58); `ghost-stack` below is a different effect, the pose
stack from ishaanthakurr.

All of these stay in the house finish: the flash only lifts toward white, the ghosts are grey, and
nothing adds saturation.

## Sound

shotbysob's five most used: metallic riser, camera flash, camera shutter, whoosh, old camera flash.
A flash and a shutter are now made here (`stylebrain sfx-basics`: `flash`, `shutter`), so the pairings
need no download:

- `pair-riser-reveal`: the riser ends on the reveal (weight, PR number, physique shot).
- `pair-camera-flash`: the flash's whine starts 0.25 s early and pops on the white frame.
- `pair-shutter-still`: two clicks as the picture stops (a held pose, a freeze).
- `pair-whoosh-whip`: a whoosh about 0.15 s before any transition that moves.
- `pair-old-flash-memory`: soft flash and shutter into a flashback.
- `pair-muffle-ring` (filianospyre's leg-press breakdown): the song goes dull under the hardest
  rep, a high ring on top (round 62's `stylebrain muffle CLIP --start A --end B --ring 0.5 --vignette 0`), then a sub hit as it comes
  back clear on lockout.

filianospyre's timeline also shows the layering: two to three sound tracks under every section
(riser, whoosh, plate hit, sub impact), never a single sound alone. itsruiz.jr names the same
three as the basics: risers for anticipation, booms for drama, swishes between scenes, with songs
around 100 to 150 BPM so the cuts can come faster.

## Pacing of gym montages

`cut-beat-montage-09`: on the three gym montages (filianospyre leg press, fitnessxgabby leg day,
adamkyu physique) shots last 0.6 to 1.0 s and land on the song's beats; filianospyre's cuts came
at 1.3, 1.8, 2.7, 3.6, 4.3, 5.8, 7.4, 9.4, 10.3, 11.1, 12.0, 12.9, 13.8 and 14.7 s (about 0.9 s a
shot), with a lift held longer than the shots around it. A lift still shows whole (`rep-check`).

## Type

- `type-serif-classic` and `type-serif-italic-mix`: the cinematic teaching look (bennettlooper,
  withian.t, its.normss, royyschneider): a plain serif in sentence case, and the words that carry
  the feeling set in italic in the same colour. `text_fx` now takes `accent_style` (`color`,
  `italic` or `both`).
- `cap-serif-single`: its.normss's captions: one word at a time mid-frame in a serif, the key word
  in a deep red, a new shot about once a second underneath.
- `text-hollow-behind` (filianospyre's CapCut tutorial): a huge word behind him whose outline is
  still drawn across his body: `stylebrain behind BASE TITLE.mov --out x.mp4 --hollow 6`.
- royyschneider's five fonts (Times New Roman, Vintage King, Brush Script, Milk And Honey, Sharpe)
  are mostly paid. The entries use the bundled DM Serif Display or the system serif; free
  look-alikes (Instrument Serif, Playfair Display, Shrikhand, Great Vibes, all OFL) can be bundled
  once Michael says yes to the download.
- hugomxnning's list of what makes an edit look machine-made is worth keeping as a check: every
  word over-animated, the same italic font everywhere, emojis and icons, dead space over 100 ms,
  everything popping in, rounded corners on every box. Built: `stylebrain unslop FILE` (captions .txt/.srt
  or a plan .json) flags the five that text and plan data show; dead space over 100 ms needs the cut
  (`preshow`).

## The three questions (its.normss)

A viewer keeps watching while the reel answers three questions, repeated and raised the whole way:

1. What am I missing? (a curiosity gap)
2. Is this for me? (name who it is for, or their pain, fear or dream)
3. Why should I care? (stakes: what it costs, what is won, how big)

and keep it simple ("more brain power equals more swiping"). `stylebrain hooks "LINE"` now reports
which of the three a hook answers, and `script-check` reports them for the first two lines. It
reads words only, so a miss is a prompt to look again, not a verdict.

heydominik's trial reel ad uses the same order as a whole reel: pain point, a bit of value, then the
ask, with a thin progress bar labelled PAIN POINT, VALUE, CTA along the bottom.
`script-check SCRIPT --pain-value-cta` labels each line and flags a script out of that order.

## Batch 2 DM lessons (Dec 2026)

- Story Loop (many.talks.biz, #34): every line that closes a question opens the next one.
  `script-check` flags a line that closes ("because", "so", "that's why", "the answer is") without
  opening ("but", "until", a question, a number promise), leaving the last line and the ask alone.
- Desire hook (kallawaymarketing, #28): an outcome the viewer wants tied to a person, "how X went from
  A to B". It is the `desire` hook type; `script-check --intent coaching` warns on a pure info hook.

## Filming (bennettlooper)

24 frames a second and a 1/50 shutter (the 180 degree rule: shutter twice the frame rate) for the
documentary look, unchanged for three years. Motion blur at 1/50 also makes whip pans and blackout
cuts blend.
