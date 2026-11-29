# Re-hooks: how often long videos raise a new question

Round 21. A re-hook is a line that gives the viewer a new reason to keep
watching: a question, a "but", a problem, a turn. This round measures how far
apart they come in long YouTube videos from Michael's reference creators. It
also checks how those videos open, against `longform-check`.

## How it was measured

- **Source:** each video's own transcript, opened with the "Show transcript"
  button in the browser pane (YouTube's segment times, about every 5 to 10 s).
- **Any turn:** a segment counts if it has one of `story.QUESTION_CUES`. That
  covers a "?", "but", "what if", "turns out", "the problem", "until",
  "wait" and the others. This is the same rule `longform-check` uses for
  `dead_stretch`.
- **Strong turn:** a stricter set: a "?", "what if", "turns out", "the
  problem", "the catch", "the question", "not what", "the truth", "but here's",
  "but then", "but the" and "except". The bare "but" is left out.
- **Gaps:** the gaps between turns, counted from 0:00 to the end.

Four videos were measured, 95 minutes in all, on 29 Nov 2026.

| video | length | any turn: per min | median gap | longest gap | gaps over 90 s | strong turn: per min | longest gap |
|---|---|---|---|---|---|---|---|
| Jeff Nippard, peptides (`H6SiAe-VObA`) | 19 min | 2.6 | 16 s | 88 s | 0 | 1.3 | 199 s |
| Jeff Nippard, brother 100-day cut (`TBrlPpviaqY`) | 38 min | 2.5 | 17 s | 102 s | 1 | 1.1 | 248 s |
| Jun Yuh, content ideas (`fKuyJHgsQ5s`) | 26 min | 3.4 | 10 s | 62 s | 0 | 2.2 | 84 s |
| Noah Anderson, Fisherman's Trail day 3 vlog (`Nl-8lgAgGnI`) | 12 min | 1.3 | 49 s | 113 s | 2 | 0.6 | 189 s |

## What it shows

1. **Talking videos raise something every 10 to 17 s.** Jeff and Jun almost
   never go 90 s without a question or a turn: one gap in 83 minutes of
   talking. The `dead_stretch` limit of 90 s fits. It flags what these
   creators don't do.
2. **Vlogs are sparser.** Noah's trail vlog goes 49 s between turns at the
   median, with two gaps over 90 s. The scenery and the walking carry those
   stretches. When `dead_stretch` flags a vlog over moving footage, that is a
   note to look at, not an error.
3. **Strong turns come about every 20 to 30 s.** Counting only questions and
   real turns, not every "but", the median gap in talking videos is 17 to 31 s.
   Even so, Jeff sometimes goes 3 to 4 minutes on small "buts" alone. The
   rhythm is a small turn every 15 s and a real question about every half
   minute, with some longer explaining stretches.
4. **They promise. They don't say "stick around".** In the first 90 s, none of
   the four says "later in the video", "stick around" or "stay tuned". Instead:
   - Jeff asks two "what if" questions, then says what the video does: "in
     this video" at 1:06, after pulling every study on it.
   - Jun says "in this video" at 0:31 and what the viewer gets from it, then
     asks them to follow along with a notepad.
   - The 100-day cut's promise is its title and the first weigh-in.

   `longform-check` flagged these openings as "No open loop".

## What changed in the editor

- **Promise phrases count:** `longform.LOOP_CUES` now also accepts "in this
  video", "in today's video", "i'm going to show you", "i'll show you" and
  "you're going to learn".
- **New wording:** the `open_loop` note now asks for a promise of what the
  viewer gets, or something saved for later.
- **Test:** `test_a_promise_of_what_the_video_gives_counts_as_an_open_loop`.
- **Unchanged:** `dead_stretch` stays at 90 s.

## For Michael's videos

- **Shorts:** in a 30 to 60 s Short, the same rhythm means one turn in the
  middle: a "but", a setback or a number.
  [pattern-interrupts.md](pattern-interrupts.md) covers the picture side of
  this.
- **Long videos, such as the road to the platform or a meet day:**
  - Say the promise inside the first minute: "in this video, I find out if I
    can total 900".
  - Then raise a question at least every minute and a half.
  - A lift on screen can carry a quiet stretch, as the trail carries Noah's.
- **House look:** a pixel "?" emote or a quest-log box ("NEW QUEST: ...") can
  show a re-hook on screen. It is an option to offer, not something to add
  unasked.

## Next to measure

- More long videos from each creator. CBum and TOGI are not yet measured.
- Turns against the retention curve, once Michael's own long videos have
  YouTube retention data.
- Whether Shorts from the creator study that have a mid-video turn (from
  `transcript_start`) reach further.
