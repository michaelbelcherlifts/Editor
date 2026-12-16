---
name: animate
description: Use when Michael asks for an animation, title, caption, callout or explainer graphic on his video, such as "show the muscles worked", "add a lower third", "pop a caption here" or "highlight this part of the frame".
---

# Animations on the timeline

Animations are HTML pages rendered frame by frame to a transparent ProRes 4444
clip, then placed above the footage as an overlay.

## House style: retro handheld RPG pixels

Since 2026-11-28 Michael's house look is a retro handheld monster-RPG pixel style:
text boxes that type on, HP bars, level-up windows, command menus, location signs,
"!" bubbles, our own ball and item sprites, and battle-style screen transitions
(`pixel_*` templates, `--style pixel` in the arsenal, marked * in listings). Never put
the franchise's name or logo on screen, and do not rip game art: everything is drawn
here. Use the general set only when he asks, and drop the pixel style for ads and
brand deals unless he says otherwise. Boxes carry his own words; game-script catchphrases
are `parody` entries, shown only with `--parody`, and used only when he asks.

Explainers in the house look: `pixel_movecard` (a lift's numbers), `pixel_checklist` (ticked cues;
set `ticks` to his words), `pixel_counter` (rep tally; set `times` to the lockouts from `reps`),
`pixel_bag` (macros, a meal, or an end card with `line` as his call to action), `pixel_trainer_card`
(intro) and `pixel_badge` (milestones). `pixel_skills` is the levelling save screen: one row per skill with its level and a bar toward the target (lifting at his official 760 of 900 kg, beginner skills LV 1, locked ones greyed), the end card for the stat-maxing series (header DAY 1 OF STAT MAXING; running shows 13:25 toward 12:00 and never says GOOD). `pixel_area` is its companion: a padlock springs open and NEW AREA UNLOCKED! types in the place's name, for a first day at something new. `pixel_ladder` is the 'Levels of ...' ladder: rungs rise from level 1, his rung lights up with YOU, unreached levels locked. `pixel_talk` puts a real exchange in speech bubbles on each
speaker's side (fill `lines` from the transcript), `pixel_nametag` says who is talking and
`pixel_progress` shows where an episode sits in a series. Series also get `pixel_episode` (EP. N and his
same opening line on frame 1) and `pixel_map` (our lifter walking to this episode's stop);
`pixel_compare` is the me-against-them scoreboard and `pixel_timer` a rest countdown (`speed` squeezes
it). `pixelate --colours 16` makes footage look like an old handheld's screen. `pixel_clock` is a
time-of-day card, `pixel_checklist --reward` a quest log, and `px-save-prompt` asks for the save on a
value beat. Series end on `pixel_next` (the next episode, his follow line) or `px-comment-prompt`;
low points get `pixel_weather` (rain, snow) or `px-hud-low`. For the hit itself: `pixel_damage` floats his number off the lockout ("+5 KG", "x3"),
`pixel_flash` flashes the frame for a frame or two (full frame, once per video at most) and
`pixel_sparkle` bursts stars from a point; `px-pair-pr-hit` stacks all three with one thud for a PR. Place each with `--hit` so its peak lands on the lockout. House-look captions: `pixel_captions` with `kind` typed (letters type out as he speaks, `box` for a plate),
cursor (the menu cursor jumps to the spoken word), tag (key words in type-badge boxes) or drop
(words drop in three steps); entries `px-cap-typed`, `px-cap-cursor`, `px-cap-tag`, `px-cap-drop`. `text_fx` has stepped entrances for the house look (`step_pop`, `step_drop`, `step_slide`, `step_grow`,
`blink_in`, `dither_in`) and exits (`step_out`, `blink_out`, `step_slide_out`); entries `px-tx-*`. `house-pixel-*` looks are an alternative grade only, never the default: colour grading belongs to
the signature look (`docs/signature-look.md`), which Michael picks. `stylebrain shake CLIP --at HIT` jolts the
picture on a hit; pair it with `sfx-place thud` on the same frame. The footage itself: `stylebrain pixelate CLIP --out` makes a
blocky copy, and `stylebrain transition --kind pixel --at CUT` dissolves through blocks over a cut.
Screen transitions in the house look are `pixel_transition` kinds: flashes, bars, grid, ball, slash, swirl,
shrink, checker, and `fade` (a dithered fade for a change of place), `doors` (halves shut on the cut) and
`drip` (columns fall in); each is fully covered round its middle, so place it with `--hit` on the cut.
`pixel_party` shows his lifts (or his week) as a party screen with levels, HP bars and a cursor on today's
pick (`px-party`, `px-party-split`). Ready-made combos: `px-pair-area-change`, `px-pair-failed-lift`,
`px-pair-rep-count`, `px-pair-episode-open`, `px-pair-joke-blink`, `px-pair-pr-hit` (see `stylebrain arsenal --kind pairing`).
`pixel_quiz` asks his question with lettered options and a countdown, and lights the answer on the reveal
(`px-quiz`, `px-quiz-guess`: comment hooks and retention beats). `pixel_guide` is a numbered field-guide card
for a food, supplement or piece of gear with stats and his note typing out (`px-guide-food`, `px-guide-gear`).
`pixel_shop` lists items with prices and buys them in turn while the money ticks down (`px-shop`: what
powerlifting costs, a food budget). `pixel_transform` swaps before and after labels faster and faster into a
white burst on the cut (`px-transform`, place with `--hit` on the cut to the after shot).
Every house-look entry's sounds come from `stylebrain sfx-basics` (chip sounds such as coin, hit8, lowhp,
miss, fanfare, tick); `px-pair-chip-sounds` lists which goes with which graphic.

## The arsenal first

For a whole edit, `uv run stylebrain arsenal-plan --beats '[{"label": "hook", "start": 0}, ...]' --seconds N`
lists options for each story beat (house look first, nothing repeated, a transition only on a
chapter change every 8 s or more) with the command to place each. It places nothing: show
Michael the options and place what he picks.

A hook at 0:00 must be on screen on frame 1: in the creator study, text on frame 1 went with the better
half of a creator's clips (mekluvin, Vince, Alex; `data/creator-study/hits_vs_flops.md`). Most entrances
start empty, so place a 0:00 hook with `effect-place ID --at 0 --frame1`, which leaves out the entrance.
`stylebrain arsenal-check --frame1` lists the hook graphics that are empty on their first frame.
`arsenal-plan` adds `--frame1` to any graphic it offers at 0:00.

To show him an option on his own footage first, `uv run stylebrain arsenal-try ID --clip FILE --at T`
makes a short MP4 of the clip around T with the entry (or every effect in a combo) laid over, placed as
`effect-place` would. It changes nothing in the edit; send him the file and place what he picks.

After adding or changing an arsenal entry, run `uv run stylebrain arsenal-check` (`--style any`
for the whole arsenal). It draws every graphic on a vertical frame and lists any that run under
the like and share buttons, the name and caption line or the top bar on Reels, TikTok or Shorts.
Fix the entry's `x`, `y` or `size` until it reports none; full-frame entries (weather, wipes) are skipped.
`uv run stylebrain arsenal-gaps` counts the entries serving each story beat, thinnest first; new
library rounds fill the top rows. Ending and follow entries in the house look: `px-save-screen`
(save bar, then SAVED!), `px-follow-yesno` (YES/NO menu), `px-continue` (countdown) and, for a lift,
`px-charge` (a meter that fills to MAX! on lockout; place with `--hit` on the lockout frame).
Low point and lift (round 21): `px-status` (his name box with a feeling tag: SORE, STUCK), `px-dots`
(a text box typing slow dots, then his short line), `px-plates` (the bar loads plate by plate to the
set's weight; set the real plates), `px-timing` (a meter stops in the green on lockout, then GOOD LIFT;
`--hit` on lockout), `px-cap-lift-call` (cue-word captions where he talks over a lift), and the pairings
`px-pair-low-point` and `px-pair-weight-reveal`.
Endings (round 22): `px-rewind` (a clock runs back to 0:00 on the last second so the reel loops; set
`start` to its length), `px-tr-loop` (covered on the last frame), `px-cap-cta` and `px-cap-cta-tag` (his
spoken ask, the comment keyword in a badge), and the pairings `px-pair-save-cta` (teaching reels: ask
for the save), `px-pair-loop-back` and `px-pair-follow-next` (series reels only).
Payoff and hook (round 23): `px-record` (a high-score table; his new best pushes the old ones down;
use his real numbers), `px-cap-payoff-number`, `px-cap-hook-drop`, and two cut recipes that change his
edit, so only on his yes: `px-cut-cold-open` (the payoff second moved to the start) and
`px-cut-payoff-ramp` (slow-mo into lockout, one flash).
`arsenal-show ID` now ends with "goes with": the pairings the entry is part of and what is placed with it,
so one pick brings up its partners. Round 24: `px-quest` and `px-quest-deadline` (a goal card in his words,
up on frame 1 with `--frame1`) and `px-pair-goal-arc` (the goal card opens, the high-score table closes).
Round 25: `px-tx-stakes` (LAST ATTEMPT blinks in), `px-tx-value-step` and `px-pair-value-list` (the point
number slides in and the frame punches in, once per point), `px-tr-walkup` (flash cut into a lift),
`px-cut-cta-punch` (tightest frame on the ask). The punch-in recipes change his framing: offer, don't apply.
Round 26: `px-freeze` and `px-pair-joke-pause` (pause screen with his label over a held frame),
`px-tr-joke-cut` (half-second checker into the punchline), `px-cap-low` (quiet captions for a low line),
`px-cap-payoff-tag` and `px-pair-stakes-set` (goal card, then the stakes line on the attempt).
Round 27: `px-trade-share` and `px-pair-share-cta` (a trade screen for the share ask), `px-tx-part2` (only
when a part 2 is planned), `px-cap-loop-line` and `px-pair-deadpan-loop` (end on a 2 s deadpan that loops;
check the join with `stylebrain loop-check`). One ask per reel: share, save or follow.
Round 28: `px-stamp` (CLEARED slams on the payoff, `--hit`) and `px-stamp-missed` (grey NOT YET on a miss),
together `px-pair-goal-fail-win` over the goal card; `px-tr-reveal-grid` (grid reveal of a result),
`px-pair-bad-day` (status, rain, quiet captions), `px-cut-hook-midline` (trim the run-up; his yes first).
Round 29: `px-attempt` (meet attempt card, frame-1 ready), `px-tx-rep-call`, `px-tx-lockout`, `px-tr-cta-shrink`,
`px-cut-loop-trim`. Big one-word text in the `pixel` family reads C as O and 5 as S at a glance: use
family `press` (Press Start 2P) for short words with C, S or digits.
Round 30 (the turn): `px-interrupt` (his setup line cut off mid-word, a red !, then the turn line),
`px-tx-but`, `px-cap-turn`, `px-pair-turn`, and `px-tr-value-fade` (between teaching points only when the place changes).
Round 31: `px-toast-joke` (an achievement toast for a bad habit), `px-toast-cta` (a light ask at the top),
`px-tx-me` (ME label over him), `px-cap-joke-drop` (punchline only), `px-cut-value-broll` (show it as he says it).
Round 32: `px-scan` and `px-scan-gear` (corner brackets close on a spot, readout types; set x, y, w, h to it),
`px-pair-hook-scan` (scan up on frame 1), `px-tr-lift-bars`, `px-cap-payoff-box`, `px-pair-cta-unlock`.
Round 33: `px-name-entry` (comment keyword rolls in like an arcade name entry), `px-tx-follow`, `px-tx-again`,
`px-tr-low-drip`, `px-pair-value-scan` (scan the fault, then the fix number), `px-cut-cta-hold` (slow the last second).
Round 34: `pixel_warning` is a striped hazard band with a blinking WARNING word and Michael's own line under it, for a hook that flags a mistake ("This will fix your deadlift."). `px-warning-joke` is the joke variant, `px-tr-joke-swirl` a short swirl into a punchline, `px-cap-lift-tag` a lift caption tag and `px-cut-lift-angle` an angle-change cut on a lift (offer it; it changes his edit). Ligatures are off on every page (Pixelify drew "fi" as one glyph that read as "A").
`pixel_sign` (`px-sign-cover`) is a pixel sign drawn at an exact box (`rect` = [left, top, right, bottom]): the frame-1 hook
that also covers an old reel's burned-in title, sized to that title and up only while it shows.
Round 35: `pixel_mail` is a pixel envelope that hops in with a NEW MESSAGE tag, then his line types into a box under FROM: sender. `px-mail` is the ask as a letter, `px-mail-low` a message from his coach for a low point (only one he really got). Also `px-cap-cta-drop`, `px-tr-cta-doors` (place with --hit), `px-cap-low-cursor` (quiet, no sound) and `px-cut-stakes-walkup` (slows the walk to the bar; offer it).
Round 36: `pixel_loading` is a segmented loading bar that fills in uneven steps over `fill` seconds, then blinks its done word (READY); set fill to his walk-up so READY lands on the first rep. Also `px-tx-lift-name`, `px-tr-lift-checker` (between sets only), `px-cap-hook-cursor`, `px-cap-value-tag`, `px-tr-value-drip` (silent) and `px-cut-hook-punch` (closer framing on the hook line; offer it).
Round 37: `pixel_chest` is our own pixel treasure chest: it shakes, flips open with sparkles at +0.5 s and the title over the item rises out (payoff number, or the free thing for a CTA). `px-chest`, `px-chest-cta` (only when there is a real free thing), `px-cap-payoff-drop`, `px-tr-payoff-ball` (once per reel, --hit), `px-tx-cta-save` (the ask for teaching reels) and `px-tr-low-fade` (silent).
Round 38: `pixel_thought` is a thought bubble: three dots step up from his head at (x, y), then a rounded box types what he is really thinking (set x, y near his head). Also `px-tx-joke-shake` (one deadpan word), `px-tx-joke-blink` (a silent bracketed aside), `px-tr-joke-flash`, `px-tr-hook-bars` (cold open into the story, --hit) and `px-cut-value-slow` (the cue rep at half speed, whole; offer it).
Round 39: `pixel_tiers` is a tier list (rows from S A B C D F, coloured labels); each pick ([tier, item], in the order he ranks) drops into its row every `step` seconds. Rankings are among the biggest teaching Shorts in his niche. `px-tiers`, `px-tiers-joke` (excuses ranked), `px-pair-hook-tiers` (ranking hook on frame 1), `px-pair-value-save`, `px-cap-low-box` and `px-cut-low-linger` (offer it).
Round 40: `pixel_lights` is meet judging lights as pixel lamps (lights "WWW", W white, R red) switching on one by one, then GOOD LIFT or NO LIFT steps in (two whites pass). `px-lights` for a judged lift, `px-lights-miss` for the low point of a meet story, `px-tr-lift-shrink` (before the attempt, --hit), `px-tx-lift-depth` (only where depth is visible) and `px-cap-lift-cursor` (real speech only).
Round 41: `pixel_odds` rolls a percent like a slot reel for `roll` seconds and lands on his honest guess, a bar filling red (under 40), yellow or green. `px-odds`, `px-pair-stakes-odds` (odds before the lift, judging lights after), `px-tx-stakes-last` (only when it is truly the last attempt), `px-cap-stakes-tag`, `px-cap-cta-cursor` and `px-tr-cta-grid`.
Round 42 (Michael, 29 Nov: each video gets its own palette, fonts and effects; pixel is one look among many and the orange `fire` box is no default): `arsenal-plan` and `arsenal-gaps` now default to every look, and plan options alternate between looks. Every pixel box takes any colour as `palette` (`#rrggbb`, or `#rrggbb/dark` for a dark fill). `stylebrain arsenal-tint NAME --from CLIP --at T` reads the frame's colours (ref-palette), picks the one that can carry an accent and prints the `--set palette=` or `--set accent=` flags for effect-place. Pick the colour, font and entries per video; don't reuse one template across videos. New non-pixel entries: `gx-meet-lights`, `gx-weight-tag`, `gx-checklist`, `gx-rep-counter` (library/arsenal/graphics.json), `tx-cta-tall` (Bebas), `tx-stakes-serif`, `tx-pr-neon` (Anton), `tx-value-mono`, `cap-cta-underline` (Inter), `cap-lift-tall`.
Round 43: named looks, so a video picks one coherent look rather than a mix: `stylebrain arsenal-looks` lists them (pixel, cinematic, clean-teaching, neon-night, editorial: fonts, accents, how many entries); `arsenal --look NAME`, `arsenal-sheet --look NAME` and `arsenal-plan --look NAME` keep to one. Entries name their looks in a `looks` list (every pixel entry is in `pixel`). Pick the look from the video's mood and story, then tint it to the video's own colour with `arsenal-tint`. New: `tr-cine-dip`, `tr-cine-leak`, `tr-teach-swipe`, `tr-neon-glitch`, `tx-cine-loop`, `tx-neon-follow`, `tx-ed-stakes`, `tx-ed-cta-box`, `cap-value-boxed`, `gx-teach-label`, `gx-ed-checklist`.
Round 44: the cinematic and neon-night looks now cover every story beat. Cinematic: `tx-cine-hook` (serif line blurring in), `tx-cine-lift` (spaced lift name), `tx-cine-joke`, `tx-cine-value` (lesson card, muted gold key word), `tx-cine-cta`, `cap-cine-subtitle` (quiet serif subtitles). Neon-night: `tx-neon-hook` (glitching cyan), `tx-neon-joke` (magenta word), `tx-neon-value` (lime decode), `cap-neon-value` (cyan and magenta keywords), `cap-neon-cta`.
Round 45: every named look now covers every story beat (`tx-teach-hook`, `tx-ed-hook` filled the last hook gaps). New look `field-report` for his Army and training-log videos: Anton and typed mono labels in olive and sand, day and time stamps (`tx-field-hook`), objective and objective-complete cards (`tx-field-stakes`, `tx-field-payoff`), numbered manual-style steps, `cap-field-talk`, `tr-field-shutter`. Never real unit insignia or uniforms as graphics.

Round 46: the phone volume slider that moves with the song (from the iPhone edit Michael sent). `volume_slider` (kind `capsule`: the tall rounded bar beside him; kind `hud`: the slim pill at the top-left) and `pixel_volume` (a pixel meter, green to yellow to red, with a pixel speaker). Levels come from `--set levels=[[t,v],...]`, or the song: `--set audio=SONG --set audio_start=S` (S = where the song is when the slider appears), else `--set bpm=N`. mode `build` climbs to full and jumps on each hit; `follow` is the loudness itself. Entries `gx-volume-build`, `gx-volume-follow`, `gx-volume-hud`, `px-volume`, `px-volume-follow`, and `pair-volume-drop` (turn it up over the build, then offer a cut to the action on the drop).

Round 47: every named look now has a transition for every story beat (`tr-cine-burn-hook`, `tr-cine-letterbox-lift`, `tr-cine-smash-black`, `tr-teach-diagonal`, `tr-teach-word-result`, `tr-teach-radial`, `tr-neon-chase`, `tr-neon-flash-magenta`, `tr-ed-blinds`, `tr-ed-iris-out`, `tr-field-bars`, `tr-field-dip-sand`, `tr-field-word-next`). The wipe's cover colour for dip, shutter, split, iris, blinds, bars, pixels, diagonal, radial and glitch is `color2`, not `color`; `tr-cine-dip` and `tr-field-shutter` had it wrong, and a test now checks that every colour an entry sets shows on screen.

Round 48: the whole iPhone swipe-down, not just the volume (Michael: "It's the Apple swipe down menu that made it so cool"). `control_center`: glass tiles drop in, the now-playing tile shows the song's cover, title and artist (read from the song's tags with `--set audio=SONG`, or `title`/`artist`/`art`), the volume bar follows the song, `focus_at` switches Do Not Disturb on with a flash of light, `tilt` turns it onto a wall. `brightness_slider` dims the picture as it drops; `stylebrain brightness CLIP --out O --levels ...` bakes the same levels into the clip so it brightens for real. Entries `gx-control-center`, `-focus`, `-wall`, `gx-brightness-dim`, `gx-brightness-up`, and `pair-phone-swipe-drop` (panel, then the volume bar, then offer a cut on the drop).

Round 49: fonts are interchangeable on every template (Michael: "make some of the fonts interchangeable"). `uv run stylebrain fonts` lists them by kind and `--sheet out.jpg` draws each one; `--set font=NAME` on any template, `--set family=` on text_fx and caption_style. New embedded (OFL): Poppins, Archivo Black, Caveat, Kalam, Oswald, Barlow Condensed, DM Serif Display, Space Mono. New families `hand`, `marker`, `black`, `narrow`, `oswald`, `round`; `serif` and `mono` now use the embedded DM Serif Display and Space Mono. Handwritten fonts look best with `uppercase: false`.

Round 50 (the CapCut and Instagram Edits gaps): `stylebrain transition --kind spin|stretch|ripple` bakes a quarter-turn spin, a vertical stretch or a zoom ripple over a cut; `stylebrain fisheye CLIP --out O --start S --end E` and `stylebrain bounce CLIP --out O --at T` make a copy of a clip with an action-cam bulge or a punch-in that springs back on a hit. Entries `cut-spin`, `cut-stretch`, `cut-ripple`, `cut-fisheye`, `cut-bounce` (all change his edit: offer them).

Round 51: lyric captions that follow the song (`lyric_captions`, styles `karaoke`, `apple` (the music app's rolling lyric view), `pop`; `pixel_lyrics`). Give `--set lrc=song.lrc` (or `lines=[[song_s, "line"]]`) and `--set start=S`, the song time at the clip's first frame. `stylebrain lyrics-lrc SONG --out song.lrc` drafts the timings with the local speech-to-text tool; singing transcribes badly, so check it by ear. Never put a real song's lyrics in the library or the repo: entries carry placeholder lines.

Round 52: a label that follows him (CapCut's body tracking, `follow_label`, styles `tag` (name tag on a leader line), `bubble` (speech bubble whose tail stays on him), `pixel` (pixel name plate)). For his clip run `stylebrain follow-label CLIP --text NAME [--sub LINE] [--point head|chest|hips|left_hand|right_hand|feet] [--style ...] --out label.mov`: MediaPipe reads his body, the path is smoothed (`--smooth`, 0 sticks, 0.9 floats), short losses are bridged and long ones hold where he was last seen. `--path-out p.json` keeps the path for `--set path=p.json`. The label stays left of the apps' buttons.

Round 53: captions in two languages (`bilingual_captions`, styles `stack`, `edits` (the app's white card), `subtitle` (film subtitles)). His words come word by word from `words` (or `text`); the second line is `--set second=` one line per group, `[[seconds, "line"]]` or a translated .srt (`stylebrain srt` gives the English one to translate). Claude writes the translation; ask Michael to have a speaker check it before posting. `lang=ES` adds a language tag.

Round 54 (the rest of Edits' In & Out set): `stylebrain transition --kind flip|glitch|displace|particles` bakes a 3D card turn (the next shot turns in from the other side; `--left` turns the other way), an RGB-split glitch with jumping slices, a liquid wave warp, or squares that drift apart and fade. Entries `cut-flip`, `cut-glitch`, `cut-displace`, `cut-particles` (all change his edit: offer them).

Round 55: `stylebrain blackout CLIP --out O --at T [--hold 0.4 --blinks 2]` flickers the picture to black and holds it until the drop; `stylebrain light-rays CLIP --out O --start S --end E --x X --y Y` streams soft rays from a light in the shot (best on a dark room with one bright light). Entries `cut-blackout`, `cut-light-rays` (both change his edit: offer them).

Round 56 (Ali Abdaal's text): `text_fx` look `paper` (ink on a torn paper scrap, ragged edges) with entry `tear_in` (slapped down crooked) and exit `tear_out`; letter entrances `spin_letters` (each letter twirls in) and `flip_letters` (each letter turns in like a card). Entries `tx-paper-tip`, `tx-paper-note`, `tx-spin-letters`, `tx-flip-letters`.

Round 57 (documentary maps): `map_route` draws a route across a map stop by stop, the camera following its head (`--set stops=[[x, y, "label"], ...]`, shares of the map; `style` atlas or night; `image=map.png` for a real map screenshot under it; `zoom` 1 to 4). The town is drawn from a seed, so nothing is downloaded. Entries `gx-map-route`, `gx-map-route-night`. It covers the whole frame, so cut to it like a b-roll shot.

Round 58 (from the tutorials Michael sent to the burner, trend-reports/dm-study): `stylebrain transition --kind maskflash` flashes the room white into the cut while he stays (MediaPipe matte; a plain flash with no person); `stylebrain dream CLIP --out O --start S --end E [--strength 0.6 --warm 0.3]` gives a stretch of a clip the soft dream glow. Entries `cut-maskflash`, `cut-dream` (both change his edit: offer them).

Round 59: `series_header` is the day-counter series line at the top of a post (`--set day=N --set text="day {n} of ... until ..."`; the number rolls up from yesterday's; styles `meme` (white band), `native` (app text), `pixel`). Entries `gx-series-meme`, `gx-series-native`, `px-series-day`. Take the day from the series in the content calendar.
Round 60: `stylebrain muffle CLIP --out OUT --start A --end B` is the "how life sounds after X hits" sound gag (burner trend report, 29 Nov): the clip's sound goes muffled through a low-pass, a vignette closes in and `--ring 0.4` adds a faint ringing in the ears, easing back out. Entries `cut-muffle`, `pair-muffle-pov`. Offer it; it changes his edit.
Round 61: `stylebrain horror CLIP --out OUT --start A --end B` is the horror-film look for a tribe joke ("my coach wrote sets of 15", burner trend report 29 Nov): drained sick green-grey, grain, vignette and a flickering light (`--flicker 0` for steady), easing in and out. Entry `cut-horror`. A gag, not his grade; offer it.
Round 62: `dream`, `horror` and `fisheye` only filter their own stretch now (ffmpeg timeline `enable`, `bake._window`); a two-second horror on a 12-second 1080x1920 clip went from 144 s to 36 s. Use `_window` on any new bake that blends a heavy copy over a stretch.
Round 63: `stylebrain shutter CLIP --out OUT --fps 24 --angle 180` gives phone footage film-like motion blur (DM reel #01, bennettlooper: "not 4K60, shutter 1/50"): it blends the frames a 180 degree shutter would catch into each output frame. Needs 60 or 120 fps footage (or `--smooth` from 30 fps, slower); on footage already shot at 1/50 it changes little. Entry `cut-shutter`.
Round 64: `stylebrain mask-glitch --at CUT` is the mask glitch from DM reel #11 (anderson.taii, transition 2): over the last 4 frames before a cut, the next shot's subject, cut out, blinks over the outgoing shot (white silhouette, the shot, the subject in colour, the shot), then the cut. The subject is a person matte, or GrabCut on the middle of the frame (`--method centre`, for a building or a bar), or `--mask PNG`. Entry `cut-mask-glitch`. Offer it.
Round 65: free look-alikes of the five cinematic fonts in DM reel #12 (royyschneider), embedded with their OFL licences: `instrument` and `instrumentitalic` (Times New Roman's look), `playfair` (Playfair Display Black, for Sharpe), `shrikhand` (Vintage King's warm 70s), `greatvibes` (Brush Script); Milk And Honey's soft serif is closest to `dmserif`. text_fx families `classic`, `classicitalic`, `didone`, `retro`, `script`. Entries `tx-cine-serif-title` (the red serif opener, often behind him), `tx-classic-serif-sub`, `tx-retro-warm`, `tx-script-signature`.
Round 66 (burner report 29 Nov, session 2): `stylebrain screen-overlay CLIP REC --at T` lays his own phone screen recording over a clip with the black keyed out (`--mode screen` glows through, `key` is solid; `--crop x,y,w,h`), the real-way Control Center (entry `cut-screen-overlay`; the drawn one is still `control_center`). `digit_roll` is an odometer: each changed digit rolls upward in its own masked column (`--set frm=585 --set to=600`, `spins`), entry `gx-digit-roll` (axisrunn's 2025 to 2026).
Round 67: `stylebrain hud CLIP --out OUT --points head,left_hand,right_hand --inset right_hand --beats T1,T2` is the HUD tracker (damnn_.danny, burner report 29 Nov): green corner boxes on body points with readouts, dotted lines between them, a grey zoom panel on one point (`--panel x,y` keeps it off the hook text), glitches on the beats. Points come from `bodypose`; hands hidden behind his head (a back squat) track badly, so check the preview. Entry `cut-hud-tracker`.
Round 68: `stylebrain rolling-shutter CLIP --out OUT --hits T1,T2` is the rolling-shutter wobble (art3.studi0, burner report 29 Nov s2): rows slide sideways in a sine wave down the frame on each hit, dying away over `--decay` (0.4 s), with a red/blue split along the wave (`--rgb`). Without `--hits` it wobbles steadily from `--start` to `--end`. Pair each hit with an impact sound; one or two a video. Entry `cut-rolling-shutter`.
Round 69: `stylebrain invert CLIP --out OUT --hits T1,T2 --hold 0.15` is the invert-subject trick (t0mmayyy, burner report 29 Nov s2): his colours flip to a negative while the room stays (MediaPipe person matte, smoothed over time); `--target background` flips the room and leaves him, `--target all` the whole frame; without `--hits` it holds from `--start` to `--end`. Two or three flashes on beats or hits. Entry `cut-invert-subject`.
Round 70: the `stats_card` template is an app-style activity card for a meet result or a run (Hybrid TG, burner report 29 Nov s3): `--set "stats=Squat=272.5 kg;Bench=180 kg;Total=762.5 kg" --set highlight=Total`, title and `sub` lines, rows landing one by one with every number counting up (decimals, commas and suffixes like "1st" kept), style glass, dark or light. `y` is its bottom edge (0.78, above the apps' caption and buttons). Our own design, no app name or logo. Entry `gx-stats-card`.
Round 71 (cinematic, Michael 3 Dec): `stylebrain transition --at T --kind burn --frames 8` is a film burn / light leak over a cut: warm orange-red light floods in from the left (`--left` for the right edge), the picture softens and overexposes to near white on the cut, then the light drains off the next shot. Slow and gentle next to a whip; for a scene change, a time jump or the walk-in to a big lift. Entry `tr-film-burn`.
Round 72 (burner tricks report 3 Dec s3): `transition --kind invertglitch --frames 2` is the inverted glitch on a cut (nunagnextdoor): the frames on the cut go negative, jump sideways and split red from blue, the frames either side shake lightly (`--frames 3` for the slower version). Entry `tr-invert-glitch`. The cutout flash with a slow-mo dip (xjedits7) is a recipe, `cut-flash-slowmo-dip`: `speed --speed 0.3 --smooth` on the half second before the cut, then `transition --kind maskflash`.
Round 73 (cinematic): `stylebrain anamorphic CLIP --out OUT --start A --end B` gives anamorphic lens streaks: small bright lights (lamps, the sun, a glint) throw thin horizontal blue streaks across the frame; big white surfaces are left alone (a top-hat keeps only lamp-sized spots). Run it before captions (burned-in text streaks). `--tint #ffb070` for a warm golden-hour streak. On horizontal footage add 2.39 bars (`letterbox`) or a 16:9 strip; on vertical footage 2.39 bars leave too thin a strip. Entries `cut-anamorphic` and `cut-widescreen-montage` (fynnhieber's 16:9 strip on black, `wide-clip --share 1 --fill film`, ~2 s a shot, one plain hook line).
Round 74 (cinematography): `stylebrain angles` lists the camera angles (dark side, shadow wide, ground level, eye level, over the shoulder, behind an object, detail close-up, top down, Dutch at ground level, tiny figure in a huge frame) and the in-camera transitions (head-turn match, movement match, lens block) from `src/stylebrain/data/cinematography.json` (doddsfilms, reelfilmschool, fynnhieber, aur.eliamoon; burner report 3 Dec s3). `shoot-list` checks a batch day names at least 4 angles in its shots and lists what to add; `angles --check "shot" ...` checks any shot lines. Arsenal entries `tr-incamera-head-turn`, `tr-incamera-move-match`, `tr-incamera-lens-block` (filmed, cut plain in the edit).
Round 75 (cinematography): `stylebrain rack-focus CLIP --out OUT --start A --end B --pull 0.8` is a rack focus: the focus starts on the room with him soft and slides onto him as the room goes soft (eased like a focus puller's ring); `--to room` pulls the other way. Person matte from MediaPipe (everyone in frame counts as subject); the soft room is blurred with his shape held out, so his colours do not bleed. `--blur 0.012` of the width is a fast prime at f/1.8. Entry `cut-rack-focus`.

Round 76 (cinematography): `stylebrain dolly-zoom CLIP --out OUT --start A --end B --way in --amount 0.25` is the dolly zoom (vertigo shot): he keeps his size while the room swells toward the camera (`--way out`: falls away; start that on a cut). The room is scaled about where he stands at the start, and the gap behind him is inpainted from the room (`bake.clean_plate`). Best on a locked-off shot with him still; everyone in frame counts as him. Entry `cut-dolly-zoom`.

Round 77 (cinematography): `stylebrain parallax PHOTO --out OUT --duration 3 --way in --push 0.08 --drift 0.03` turns a still into a 2.5D camera move: he pushes in and slides one way while the room (him painted out, `bake.clean_plate`) creeps in and slides the other. `--way out` pulls back, `--way side` only slides. Keep the push small so the painted room does not show. Entry `cut-parallax-photo`.

Round 78 (cinematography): `stylebrain silhouette CLIP --out OUT --start A --end B --fade 0.5 --amount 0.85 --rim 0.8` fades him to a backlit silhouette with a thin rim of the room's light on his edge (doddsfilms, "shoot the dark side"), held to `--end` where he snaps back for the reveal. Use it on wide and medium shots against a bright room; up close the matte edge can look cut out. No colour is added. Entry `cut-silhouette`.

Round 79 (cinematography): `stylebrain camera-float CLIP --out OUT --start A --end B --amount 0.006 --roll 0.4 --speed 0.35` gives a tripod shot the slow drift and tilt of a handheld or gimbal operator (three slow sines per axis, `bake.handheld_path`), eased in and out, pushed in just enough to hide the edges. For talking shots and b-roll, not lifts. Entry `cut-camera-float`.

Round 80 (transitions): `stylebrain match-find A B --sheet SHEET.jpg` finds frame match cuts across two clips (docs/techniques/match-cuts.md). Entry `tr-frame-match`.

Round 81 (cinematography): `stylebrain tilt-shift CLIP --out OUT --focus 0.6 --band 0.18 --blur 0.012` is a tilt-shift lens: a level sharp band, soft above and below, so a high wide shot looks like a model; speed it up with `speed` for the miniature look. Entry `cut-tilt-shift`.

Round 82 (burner report 5 Dec): the whip has a camera whip's three settings: `stylebrain transition --at CUT --kind whip --direction right|left|up|down --distance 1.5 --smear 1.2` (distance is how far it throws the picture, smear how much it blurs; 1 and 1 are the old whip). Entry `tr-camera-whip`.

Round 83 (burner report 5 Dec): `stylebrain pop-out CLIP --out OUT --start A --end B --zoom 1.12 --dy -0.02 --angle -4 [--outline 0.008]` lifts a cut-out copy of him off the frame over a soft shadow while the shot plays under it (simonvollert's held cutout). Everyone in frame counts as him. Entry `cut-pop-out`.

Round 84 (Michael, 7 Dec): `stylebrain transition --at CUT --kind blastoff --frames 14` is the villain blast-off: the picture spins away into an evening sky, a twinkle on the cut, the next shot opens out of our own spinning star crest. Never the show's emblem or the team's name. Entry `tr-blast-off`.

Round 85 (DM study 7 Dec, simon__saad): `stylebrain clone CLIP --out OUT --copies 2 --spacing 0.3 --delay 0.25` puts copies of him beside him (person matte), each a beat behind with --delay; `stylebrain mirror CLIP --out OUT --keep left` reflects one half onto the other. Entries `cut-clone`, `cut-mirror`.

Round 86 (DM study 7 Dec, filianospyre): `stylebrain flicker CLIP --out OUT --start A --end B --rate 8 --room 0.55` darkens the room and flickers him as a glowing white figure like a failing light, ending lit. Entry `cut-flicker-silhouette`.

Round 87 (DM study 7 Dec, cal1star): `stylebrain strip-collage CLIP1 ... FINAL --out OUT --duration 3 --strips 6` is a montage opener: the clips arrive as tall strips, wide bands slide in over them, then the last clip takes over band by band and plays on for `--tail`. Sound is the last clip's. Entry `tr-strip-collage`.

Round 88 (DM study 7 Dec, simon__saad): the `camcorder` template is a camera viewfinder over a clip (blinking REC, running timecode from `start_tc`, corner brackets, battery, `tag` and `lens`, optional `label` naming the effect or moment, `grain` scan lines). Generic only: it refuses a camera maker's name or model. Entry `gx-camcorder`.

Round 89 (DM study 7 Dec, temasever666): `lyric_captions` style `bigword` puts one huge, widely spaced word on screen at a time on its beat, over the lifter (`y` 0.42), every third word soft and see-through. Entry `cap-lyrics-bigword` (dark red, Oswald). One word per .lrc line lands each word exactly on its beat.

Round 90 (DM study 7 Dec, thisiszohair): `stylebrain card FACE CARD --out OUT` is the breakdown layout (him talking full frame, dimmed, a screen card over the lower middle, his sound kept), and the `drawn_marks` template draws white hand-drawn arrows, circles and underlines on over it (`--set marks='arrow 0.2,0.4 0.4,0.6 @0.5;circle 0.6,0.65 0.12 @1.4'`). Entries `cut-breakdown-card`, `gx-drawn-marks`.

Round 91 (burner report 5 Dec, themotionpulse): `transition --kind vortex` twists the picture round the centre into the cut (hardest in the middle, the edges hardly moving) and untwists out of it. Entry `tr-vortex`.

Before building anything, look in the arsenal: `uv run stylebrain arsenal --beat hook`
(or `--kind text|caption|transition|cut|pairing`, `--energy 3-5`, `--creator togi`,
`--find word`). `arsenal-show ID --at TIME` explains one entry and prints the sounds
that go with it; `effect-place ID --at TIME --set text=...` places a graphic entry.
For a transition, add `--hit` so TIME is its fully covered frame (the cut or the music hit), not its
start; to-music cuts land on the hit or `--early 1`, never late. A text box may come up to
`--early 3` frames before the first syllable of its line. Place its sound with `sfx.sound_for`, which
lands the sound's loudest moment on the frame; don't offset sounds by hand.
`arsenal-sheet --kind text --out sheet.jpg` previews a set. Transitions go with their
middle on the cut. When you build something new that works, add it to
`library/arsenal/` so it is there next time.

## Ready-made templates

Run `uv run stylebrain templates` for the list. Today:

| Template | For | Key settings |
| --- | --- | --- |
| `caption_pop` | A short phrase popping in word by word | `text`, `accent_words`, `duration`, `size`, `y` |
| `lower_third` | Name and title | `name`, `title`, `accent`, `x`, `y` |
| `callout` | A box drawn round part of the frame, with a label | `text`, `box` = [x, y, w, h] as fractions |
| `captions` | Running captions with the spoken word highlighted | `words` = [{word, start, end}] |
| `muscle_diagram` | Body figure with muscles lighting up | `title`, `highlights`, `side` |
| `kinetic_type` | Huge tilted word-by-word titles, one key word in colour (TOGI style) | `words` or `text`, `accent_words`, `per_group`, `y` |
| `kinetic_scatter` | TOGI's measured look: words snap on around the frame, white behind him, blue in front, set swaps at once (saved as effect `togi-kinetic`) | `words`, `accent_words`, `tilt_words`, `breaks`, `positions`, `layer` (back / front / all) |
| `mid_captions` | One to three words at a time, mid-frame | `words` or `text`, `max_words`, `accent_words` |
| `title_bar` | A title held for the whole video | `text`, `duration` (the video's length), `sub`, `light` |
| `end_card` | Numbers or macros counting up on a card | `items` = [{label, value, unit}], `title` |
| `counter` | Rep counter ticking on each rep, or a day counter | `ticks` (rep times) or `value`, `label`, `total` |
| `hud_card` | Game-style stake and payoff cards: `mission` (the goal), `passed`, `failed` (frame darkens), `warning` (hazard bar for "Do NOT let a ... see this" hooks). Our own look, never a game's logo or font | `text`, `kind`, `sub` (e.g. "+RESPECT"), `duration`, `y` |
| `checklist` | A numbered checklist ("pass all five...") ticking or crossing item by item, timed to the voice-over | `items` (text, or {text, pass: false}), `ticks`, `title` |
| `weight_tag` | The weight held at the top in both units ("365 LBS / 166 KG"), yellow, for a whole lift (tracker slot) | `lbs` or `kg`, `duration`, `y` |
| `dialogue` | Each spoken line in quotes as it is said, one at a time (pop-up slot): real moments with strangers or teammates | `lines` ([{text, at, end}]), `y` |
| `tally` | A running total that climbs as amounts land, a "+650 BREAKFAST" pop on each, optional goal bar (tracker slot): eat-like-me challenges, what I eat in a day, protein for $X | `adds` ([{at, amount, note}]), `goal`, `unit`, `label` |
| `countdown` | A "ranking X, wait for #1" board: slots #1 to #N fill from the bottom rank up on the word, a big rank number and note pop with each pick, #1 stays ??? until the reveal (top of frame): rankings, tier talk, "every test event ranked" | `picks` ([{at, label, note}], last rank first), `title`, `tease`, `hold` |
| `meet_lights` | The three referee lights of a meet, white or red, lighting in turn | `lights` = ["white","white","red"], `label` (e.g. "GOOD LIFT") |
| `clipper` | Vertical frame: bands round a fitted landscape clip, headline on top | `headline`, `sub`, `duration`, `accent_words` |
| `lift_diagram` | Muscle diagram preset for a lift | `lift` (bench, squat, deadlift, sumo_deadlift, rdl, overhead_press, row, pull_up, dip, hip_thrust, lunge, close_grip_bench, low_bar_squat), `only` |
| `letterbox` | Cinematic black bars that slide in top and bottom over a pose | `ratio` (2.39 cinema), `duration`, `slide` (0 cuts them in) |
| `spaced_title` | Cinematic title words one at a time: wide-spaced condensed capitals, worn texture, soft fade (Blaze Kennedy style, see `docs/cinematic-editing.md`) | `words` or `text`, `per_group`, `size`, `spacing`, `y`, `rough` |
| `plain_captions` | Quiet captions: one or two words in plain bold white, no box, outline or colour | `words` or `text`, `max_words`, `size`, `y`, `uppercase` |
| `burst` | Hand-drawn marks bursting out around a point on a hit or lockout | `x`, `y`, `radius`, `duration`, `strokes` |
| `form_cue` | Arrows, lines and measured joint angles over a freeze frame | `arrows`, `lines`, `angles` (points as [x, y] fractions) |
| `tempo_counter` | Rep tempo counted down phase by phase | `tempo` such as "3-1-1-0", `reps` |
| `compare_chart` | Bars that grow and count, for comparisons | `bars` = [{label, value}], `highlight`, `unit` |
| `html` | Any hand-written animation file | `path`, `duration`, plus `{{placeholders}}` |

Cards (`muscle_diagram`, `lift_diagram`, `end_card`, `compare_chart`) stay out of the
running-caption band so they never cover captions: 70% to 92% down a landscape frame,
56% to 80% down a vertical one (where they also stay below the apps' top bar). Pass
`keep_clear` as another [top, bottom] band if captions sit elsewhere, or `null` to turn it off.

## Where it goes on a vertical video

Read `docs/techniques/placement.md`. `uv run stylebrain placement` prints the template:
the safe box every app leaves clear (8% to 80% down, 6% to 94% across, and left of 86%
below the middle, where the like and share buttons are) and a slot for each kind of
text, measured from reference creators: hook 10 to 30% on frame 1, tracker or counter
10 to 18%, callout 12 to 24%, pop-up 34 to 62% beside the face, captions 58 to 74%,
the house text box 63 to 78%. Put a graphic in its slot (`y` on most templates).
`build` and `export` print any overlay that lands under an app's buttons or on another
overlay; `placement-check` lists every overlay's box, and `placement-guide` draws the
template as a picture to lay over the edit in Resolve (switch that track off before export).

Every graphic should serve a story beat (stakes, turn or payoff). Say which one when
offering it.

`muscle_diagram` highlights are muscle names, or `{"muscle", "label", "at", "role"}`
with role `primary` or `secondary`. Known muscles: traps, shoulders, rear delts,
chest, biceps, triceps, forearms, abs, obliques, quads, calves, lats, lower back,
glutes, hamstrings. Front and back views are picked automatically.

## Steps

1. Work out where it goes (playhead, marker, a spoken phrase, or a time) and how
   long it should stay.
2. Try it: `uv run stylebrain render TEMPLATE --params '{...}' --out /tmp/try.mov`,
   pull a frame with ffmpeg over a still of his footage, and look at it before
   placing it.
3. Save it if it will be reused: `uv run stylebrain effect-save NAME --template T --params '{...}' --about "..."`.
4. Place it: `uv run stylebrain effect-place NAME --at TIME --set text="..."`, then
   `uv run stylebrain build`.

For 4K or vertical timelines pass `--width` and `--height`; templates scale to fit.

## When no template fits

Write a new HTML file in `library/effects/`. Rules for the page:

- Transparent background, no external files or fonts from the network.
- Animate with CSS animations (or the Web Animations API). The renderer pauses
  them and steps time. For script-driven motion, define `window.seek = (seconds) => {...}`.
- Use `{{name}}` where text should be replaceable.

Save it with `--template html --params '{"path": "library/effects/NAME.html", "duration": 3}'`.

## Words behind the person

An overlay always sits on top of the footage. For text that goes behind Michael
(`kinetic_scatter` white words), render `layer=back` and `layer=front` as two clips, and
stack them in Resolve: footage, back layer, a Magic Mask cut-out of Michael (Studio),
front layer. Say that the cut-out is a manual Resolve step.

## Facts on screen

The `lift_diagram` presets are a coaching summary chosen by Claude. Show Michael the
preset (muscles and which are primary) before it goes in a final cut. `form_cue`
measures angles from the points you place, so place them on the joints in the frame.

For teaching graphics (muscles worked, form cues, numbers), state what you chose
and why, and ask Michael to confirm before it goes in a final cut. He is the expert.

## Timing to speech

To sync highlights to words, find each word with `stylebrain find`, subtract the
overlay's start time, and pass the results as `at` values.

## Fonts

Every built-in template takes a `font` parameter: one of inter, helvetica,
impact, condensed, rounded, serif, mono, or the exact name of a font installed
on the computer doing the render. A font that is not installed falls back to
the default without an error, so look at the rendered frame before saying it
is set in that font.
