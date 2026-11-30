# Where captions, pop-ups and graphics go

Two questions: where on the screen, and when in the video. The answers are
built into the editor as a template (`src/stylebrain/placement.py`):
`stylebrain placement` prints it, `placement-guide` draws it, and `build`,
`export` and `placement-check` check every overlay against it.

## The apps cover part of every video

Instagram Reels, TikTok and YouTube Shorts draw their own buttons and text on
top of the video. Anything under them is unreadable. None of the three
publishes these areas for ordinary posts; Meta, TikTok and Google publish them
only for ads. The numbers below follow the organic measurements in the
guides, with a margin, as "always covered", and the ad templates as
"sometimes covered" (an expanded caption, a long title, an ad's button).
Shares of a 1080x1920 frame:

| app | always covered | sometimes covered |
|---|---|---|
| Instagram Reels | top 8% (Reels header); bottom 20% (name, caption, audio line); right 13% from 48% down (like, comment, share, audio) | 65 to 80% down (expanded caption, ad button); 8 to 14% down |
| TikTok | top 7% (Following / For You); bottom 17% (name, caption, sound); right 12% from 44% down | 66 to 83% down (long caption, ad button); 7 to 12.5% down |
| YouTube Shorts | top 6%; bottom 20% (channel, title, Subscribe); right 14% from 45% down | 75 to 80% down (open description, ad); 6 to 10% down |

**The safe box for a reel posted to all three:** 8% to 80% down, 6% to 94%
across, and left of 86% across below the middle of the frame. Words that
matter most (the hook, a number) do best between 14% and 65% down, clear of
even the sometimes-covered areas.

Sources: the guides compared by Solid Labs, Vidova, AdaptlyPost, Shino and
ToolsWebPro (2026), which disagree by up to 340 px at the bottom; Solid Labs
checked that the official numbers (Meta 14% / 35% / 6%, TikTok's in-feed
template, Google's Shorts ads) are for ads.

## Where reference creators put text (measured 28 Nov 2026)

Seven Shorts were opened in the browser pane and looked at frame by frame,
with a line every 10% of the height (`data/technique-research/textmap.js`,
`txgrab` and `txshow`).

| Short | views | what is on screen, and where (share of the height from the top) |
|---|---|---|
| Jeff Nippard, "Everyone Is Confused About Shoulder Training" | 12M | small plain white captions, sentence case, no outline, at 18 to 22% on a full frame or at the seam (44 to 50%) of a split frame; charts in a box filling the lower half of a split |
| Russel Orhii, "-20 aura" | 53K | one hook, "I ALMOST LOST IT ALL", big yellow condensed capitals in two lines at 8 to 30%, above his head, on frame 1 and gone by 5 s; nothing else |
| Russel Orhii, protein (sponsored) | 65K | small yellow captions at 78 to 80% the whole way (only clear of YouTube's bar, not Instagram's); a "760LBS" callout at 15 to 20% on the lift |
| Noah Anderson, "Can I eat 5,000 calories in one day?" | 346K | a calorie counter at 12 to 16%, centred, on screen from 8 s to the end and changing on each food; one-word white captions at 67 to 69%; the "Over/Under 5,000" hook at 38 to 45% at 4 s |
| Vince Wilkinson, "3 factors for getting lean" | 64K | no captions; two before-and-after photos side by side at 58 to 88% on frame 1 only; his face at 25 to 50% |
| The Tren Twins, "When someone asks who's the stronger twin" | 2.1M | no text at all |
| Vince Wilkinson, "Any questions?" (round 1) | 262K | wordless lifting to music, no text |

Seven Shorts from five creators is a first sample. What they agree on:

1. **Nothing important sits in the bottom 20%.** Only one of seven (a
   sponsored one) puts captions below 75%, and those would sit under
   Instagram's caption line.
2. **The hook goes in the top third, on frame 1, and leaves within about
   5 seconds.** It sits above the head, never over the face.
3. **A running number (calories, a day count, a total) lives at the top,
   12 to 18%, and stays.** It changes on each beat, so it doubles as the
   video's progress bar.
4. **Captions go about two thirds down (58 to 74%), small, and only while
   someone talks.** The wordless lifting Shorts have none. The big
   bouncy word-by-word look is absent from all seven.
5. **Pop-ups (photos, charts, a card) go in the middle band, beside or below
   the face, for a beat.** Faces sit at 25 to 50%, so a pop-up takes the
   space next to or under the face, not over it.
6. **A lift on screen gets no text over the bar path.** Text that names the
   lift (a weight, "PR") goes above the head.

## The template

| slot | where (share of the height) | when |
|---|---|---|
| hook | 10 to 30% | on frame 1, gone by about 3 to 5 s |
| tracker (counter, day number, running total) | 10 to 18% | from its start to the end, changing on each beat |
| callout (a weight, a PR) | 12 to 24% | a second or two on the beat it names |
| pop-up (photo, chart, card, notification) | 34 to 62% | 1 to 3 s, beside the face |
| caption | 58 to 74% | while he talks |
| house text box (pixel RPG dialogue, menu) | 63 to 78% | his own line, typed from its first syllable |

What changed in the editor because of this:

- The house pixel text box and menu sat at 80% down (their box reached 85%),
  under Instagram's name and caption line and YouTube's title. On a vertical
  frame they now sit at 70.5% (63 to 78%), and the box runs from 5% to 80%
  across so its right end and arrow are not under the like and share buttons.
  Landscape keeps 80% and the full width. `y` still sets it by hand. Before and
  after over his deadlift reel: `/mnt/project-files/style-brain/placement/`.
- Cards (muscle diagram, charts, end card) used to keep out of 70 to 92%,
  which on a vertical frame is where the apps' caption line is, and let them
  run over the house captions at 59 to 65%. On a vertical frame they now keep
  out of 56 to 80% and below the top bar.
- `build` and `export` read each overlay's own pixels (its transparency) and
  say when one lands under an app's buttons, when two on screen together
  cover each other, when the first text arrives after half a second, and when
  three graphics start within two seconds. They never move anything.

## In the house pixel RPG look

- The text box is the caption slot's partner: when the box is up, it is the
  caption, so do not run captions under it.
- The battle HUD's enemy box (top left) is a tracker: keep it in 10 to 18%.
  The player box (lower right) must stay left of 86% across: the like and
  share buttons are there on every app.
- Emotes (!, ?, ...) go above the head, in the callout band, not over the face.

## Where text sits against reach (round 17, creator study)

The creator study scans each Short second by second and records which of six
horizontal bands its text is in (0 is the top, 5 the bottom). Each Short's
reach was ranked against the same creator's other Shorts (232 Shorts, 11
creators).

| text in the first 3 s, average band | Shorts | median reach rank |
|---|---|---|
| top (bands 0 to 1, top quarter) | 68 | 0.49 |
| upper middle (about band 2) | 36 | 0.55 |
| lower middle (about band 3) | 53 | 0.50 |
| low (band 3.5 and down, below about 58%) | 34 | **0.65** |

- **Overall, text lower on screen goes with more reach.** For the average
  text position over the whole Short, rho is +0.20 (p 0.004, n 217). It holds
  with text on frame 1, text share, motion, cuts and length held equal (rho
  +0.21, p 0.002). For text in the first 3 s, rho is +0.17 (p 0.02); for text
  after 3 s, +0.18 (p 0.009).
- **Text at the very top shows no gain** (`text_top_share`, rho -0.01).
- **Creators differ.** CBum (+0.49), Good Good (+0.66) and Alex Eubank
  (+0.48) lean low; Noah Anderson leans high (-0.23); Vince Wilkinson shows
  nothing (+0.04).
- **The limit:** the scan can't tell a hook from a caption. A Short that
  talks from its first word usually has captions low from frame 1, so "low
  early text" may partly mean "captions from the start" rather than "the
  hook placed low". Read it as: a hook down where the captions run did at
  least as well as one at the top.

What changed: a new `hook_low` slot (55 to 72% of the height), for a hook
that sits where the captions will run, so the eye stays in one place from
frame 1. It sits above every app's covered area. The top `hook` slot stays
as the default, because the measured reference hooks (Russel Orhii, Noah
Anderson) sit there. `hook_low` is an option to offer and to test in trial
reels (the hook-text version).

## How big captions are (round 27, 29 Nov 2026)

- **Script:** `data/technique-research/capsize.js`, pasted into a YouTube
  Shorts page in the browser pane. Look at a frame to find the caption band,
  then run `await csrun([top, bottom], 12)`.
- **What it reads:** it seeks to 12 frames and finds caption pixels inside the
  band with the colour-agnostic rule from `capword.js`. It keeps only the
  densest cluster of text, so lights and shirts beside the caption drop out.
- **Letter height:** the tallest run of text rows, as a share of the frame
  height. That is cap height for capitals, and includes the outline.
- **Line width:** the cluster's span, as a share of the frame width.
- **Check:** in headless Chromium, yellow Anton with a black outline read a
  letter height of 0.080 (the fill alone is 0.082) and a width of 0.74 (0.73).

| Short | caption | letter height | line width |
|---|---|---|---|
| MekLuvin (`B_UIeWKgmsk`) | one word, white capitals | 4.2% | 18% |
| Alex Eubank (`xY9J8F-168w`) | two or three words, white and yellow capitals | 2.2% | 44% |
| Jun Yuh (`1TUqBo-GJDM`) | one word, small lowercase | 2.0% | 14% |
| Vince Wilkinson (`bP-IxpAmtck`) | the price tracker, serif digits | 4.7% | 17% |

Good Good's captions (round 26) were smaller still, too small to read at this
width. Each row is the median of the frames that had a caption: 8 to 12 of 12.

What it shows:

1. **Spoken captions come in two sizes.** Gag and skit Shorts (MekLuvin) use
   one bold word, about 4% of the frame height. Talking and story Shorts
   (Alex, Jun, Good Good) keep the words small, about 2%, so the face and the
   picture carry the moment.
2. **A number that is the story is big.** Vince's running price total is
   the largest text measured, at 4.7%.
3. **No caption line runs past half the width.** The widest was Alex's
   three-word line, at 44%.

The editor's `house_captions` set 100 px Montserrat Black on a 1920 px frame.
That is a cap height of about 3.6%, or about 4.3% with the 7 px outline. That
matches the bold one-word group. For a calm talking or story video, the
smaller group is about `--set size=55`. That size is Michael's call; the
default has not changed. A group of three words can run wider than these
references. `max_chars` (16) and the 86% box keep it to two lines.

## Next to measure

- The same frame-by-frame look at Instagram Reels from his creators (Dylan
  Turner, Adam Yu), since Instagram is his main app.
- Caption size on Instagram Reels, and on more talking Shorts. Four were
  measured in round 27.
- When pop-ups come in against the beats of speech (on the word, before it).
