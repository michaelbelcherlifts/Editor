# Creatures behind him in photos: where they go and how they stand

Michael's notes (28 Nov 2026) on the first round of `summon`: "Some of these overlap with me and cut through
my body", and "repose some of the [creatures] or move them around so it makes sense with the location".
These are the staging rules `summon` now follows, from how compositors place a CG character next to a real
person, checked on 11 of his own posing photos from his Instagram carousels.

## Rules

1. **Real size.** Each creature is scaled from its real height (the open data's height) against his
   (`--my-height`, 1.8 m by default). Small ones sit on his shoulder (up to 0.55 m) or stand at his feet (up
   to 1 m); his size stands beside him (up to 1.5 m); bigger ones tower behind him; big fliers go in the sky.
   A real-size creature that would be tiny in the frame is grown to a minimum share of his height.
2. **Never through him.** It may not show on both sides of his body (left of his left edge and right of his
   right edge): that reads as a spear through his torso. Its head is never hidden behind him.
3. **Depth.** Behind him means a little of it is hidden by him (about an eighth) and its feet stand higher
   in the frame than his (further back). Beside him means the same ground line and no overlap.
4. **Head in the picture.** The frame may cut its feet (close shots) and the side away from its face,
   never its head.
5. **Close shots.** When the frame cuts him at the thighs, his feet and so its feet are out of the picture:
   it stands cut by the frame bottom with its head level with his shoulders or above, or further back on the
   floor behind him.
6. **Facing.** It leans toward him, or faces the camera. Mirroring is tried both ways.
7. **Poses.** Each creature has several official poses (artwork, 3D render, the game sprites of each era,
   and the sprite seen from behind). `summon` tries the artwork and the render and keeps the one that fits the
   space; `--pose back` puts it beside him looking the same way when he is shown from behind.
8. **One pixel grid.** Every creature is pixelated to the same pixel size on screen, whatever its size, so a
   carousel reads as one set (about 90 pixels across the short side: rule 28).
9. **Light to scale.** A small creature lights less of the room and less of his edge than a big one.

## How to use it

- `--options 3` writes three different takes (pose, side, mirror) to pick from.
- `--place behind|beside|sky|shoulder|ground`, `--side`, `--pose`, `--height` pin any choice.
- Full-body photos with open space on one side work best. A pose that fills the frame (arms out wide) leaves
  no room: the creature then goes small and further back, or say which side with `--side`.

## Composition, colour and groups (round 3)

Michael's notes (28 Nov 2026) on round 2: going behind him without cutting through him is "much, much
better", but none of the pictures worked yet: study composition, choose creatures by colour, maybe change
the background a little, and look at couples and owner-with-pet photos for where he and one or more creatures
go. What we took from the guides (sources below), and what `summon` does with it:

10. **Nothing grows out of his head.** No part of a creature sits in the space behind his head and neck.
    Portrait guides warn against things sticking out of a subject's head; it was also why Gyarados and
    Suicune read as going through him.
11. **Balance and space.** A smaller second subject on the open side balances the main one; centring both
    is the weakest choice. The score (`compose.composition`) weighs his and its area across the frame
    centre, puts the two heads at different heights (a diagonal, like a taller and a shorter partner), puts
    its head near a line of thirds, and keeps it off the frame edge unless the frame cuts it on purpose.
12. **Colour.** A colour opposite another on the wheel pops; neighbours are calm; a quarter turn tends to
    clash. One colour should lead and the other stay small (about 70/30 or 90/10). The creature's colour is
    the hue that covers most of it (its light and dark shades added up), not a small accent.
    - A room with a clear colour: pick a creature opposite it (`summon-pick` ranks them).
    - A dark room (most of his gym posing shots): the room gives no colour, so the creature is paired with
      him. His skin is warm, so cool creatures (blue, teal) pop: the teal and orange of film posters.
    - `summon PHOTO auto` uses the top pick; `auto:3` makes three.
13. **Groups like a person with a pet.** One big creature behind on one side, a small one at his feet or
    perched on his shoulder or raised arm on the other side: a triangle of heads. Never two giants fighting
    for the frame. `--together` composes them in one picture; with `auto:2 --together` the pick is one big
    and one small.
14. **Small ones are never blown up.** A creature up to 0.9 m goes on his shoulder or at his feet or not at
    all. A perched one must have his shoulder or arm under its feet, not air. A big one is never shrunk to
    stand in front of him.
15. **Calm the room.** A room brighter or busier than him competes with him; darken it toward the edges.
    `--stage pop` darkens the edges and takes a little colour out of the room; `dusk` goes darker for the
    glow to carry; `tint` leans the room a little toward the opposite of the creature's colour. Only the
    room changes, never him, and no stage adds saturation. A big creature's glow is a light touch, so it
    doesn't wash the room in its own colour (which kills the contrast picked in rule 12).

Still unproven: which of these Michael likes (round 3 samples in project files `photo-creatures/round3/`),
and photos where he fills the frame (arms out wide in a tight crop) still leave little room.

### Sources

- Portrait composition: thirds, negative space, background brightness, layering:
  slrlounge.com (Portrait Composition: 12 Techniques); bhphotovideo.com (Beginner's Guide to Portrait
  Composition).
- Two people of different heights: petapixel.com (How to Photograph Couples with a Height Difference, 2021);
  digitalcameraworld.com (couple photography poses).
- Person with pet: shotkit.com (pet and owner poses; family photos with pets).
- Compositing: horizon and scale (creativelive.com, Jesus Ramirez, matching perspective); contact shadows and
  ground contact (dreamina.capcut.com, product scene scale and contact shadows).
- Colour: petapixel.com (complementary colours in photography); phlearn.com (guide to complementary colours).

## Camera, behaviour and keeping him clean (round 4)

Michael's notes (28 Nov 2026) on round 3: only the Lapras was close. "Consider the location of the camera"
and "what type of [creature] they are, because it doesn't make sense for Pikachu to be flying and Articuno to
be on the ground"; and the blue glow "bleeding into" him took away from him. So:

16. **Behaviour from body shape and kind.** The open data gives each creature a body shape (wings, bug-wings,
    squiggle, fish, quadruped, upright, humanoid, ball, heads, tentacles...). `summon.behaviour` reads it:
    - **flies**: wings or bug-wings, or a flying serpent (Rayquaza, Gyarados). Never stands: in the air
      beside him (`air`), big ones in the sky; small birds perch on a shoulder or raised arm.
    - **floats**: a ghost or psychic ball, heads or tentacles (Gastly), plus known hoverers (Mew, Darkrai):
      just off the floor (`float`).
    - **walks**: everything else stands on the floor, never flies; fish shapes (Lapras) rest on it. Small
      walkers sit at his feet like a pet (or on his shoulder when the floor is out of the picture, up to
      0.6 m); a winged walker (Charizard) may take off only when there is no floor room.
17. **Resting poses for small ones.** On the floor or a shoulder a small creature uses the game's idle
    sprite, which stands square on its feet; the official artwork often leaps or waves and read as flying.
18. **Camera height and perspective.** The horizon is at the camera's height (about waist height, 1 m, for
    full-body shots; `--camera` to change it), and every figure standing on the same floor is cut by the
    horizon at that real height. So a creature of real height R with its feet at y is (y − horizon) × R ÷
    camera tall: further back means its feet higher in the frame and smaller, by the same rule as him.
    A pet at his feet must be seen whole, on a floor that is in the picture.
19. **He stays clean.** None of the creature's glow, haze or sparks lands on him or just round his outline,
    no coloured light on his skin (`--rim` adds a thin edge only when asked), and his edge is firm so the lit
    room doesn't show through a soft halo.

What this can't know yet: how deep the room is. In his gym shots the wall is close behind him, so a big
creature placed far back by perspective can look like it is inside the wall; `--place beside` or a photo with
open floor fixes that.

More sources: Detective Pikachu's VFX (creatures blocked with stand-ins at their real height, kept as
ordinary members of the scene; beforesandafters.com, awn.com); horizon at camera height, about waist height
for full-body shots (uniquephoto.com Q&A; creativelive.com, Jesus Ramirez, examples of perspective in
compositing); Chace Mao's real-life Pokemon photos (Lapras by a pool, Machamp beside a man lifting, Pikachu
on a shoulder; boredpanda.com).

## A creature that complements his pose (round 5, `summon-pose`)

Michael (28 Nov 2026) on round 4: "the biggest thing is that it needs to complement the pose that I'm doing",
with the background and the whole photo edited too (the neon look and depth masking from the grade work).

20. **Read his pose.** MediaPipe's body landmarks sort the still into double biceps, one-arm flex, side pose,
    arm out (and where it points), relaxed, or back pose (the landmarks can't tell front from back, so a head
    showing more hair than face counts as his back). `--his-pose` corrects a wrong reading.
21. **Answer it with a real pose.** `posematch.PARTNERS` lists, per pose, creatures whose official art
    already strikes an answering pose (checked by eye): Machamp, Buzzwole, Primeape and Conkeldurr flexing
    next to his double biceps (mirrored, like a couple's matching pose); backs (Machamp's back sprite) next
    to his back pose; Hitmonchan, Lucario and Gallade side stances echoing his side pose; an action pose on
    the side he points to, facing where he points; Gengar's grin next to his tongue out. The 'dream' poses
    (a second drawn set, to number 649) add more choices.
22. **Outline match.** Each candidate pose (and its mirror image) is laid over his silhouette, his mirrored
    for a mirror pose; the one whose head and arms echo his scores highest.
23. **Posing partner size.** A partner that is his size or bigger is shown near his height (0.75 to 1.1
    of him), heads a little apart. A small one keeps its real size at his feet.
24. **One finished picture.** The composite goes through his signature look (`neon` by default, `--look`)
    with the depth matte covering him and the creature together, so both lead and the room calms.

Not solved yet: a photo where he fills the frame (back pose with arms wide) leaves no room for a partner his
size; the partner then stands further back and smaller, or there is no take.

## Synergy and positional awareness (round 6)

Michael on round 5: the punching Machamp was right ("a C rating"); for the tongue-out photo "I would edit a
lickitung … that's some synergy there. Instead of just the Gengar who's just kind of hanging out"; and "the
Lucarios are … not standing on the ground. They're just kind of floating."

25. **Match what he is doing, not only how he stands.** `summon-pose --theme` picks creatures known for the
    same thing: `tongue` (Lickitung, Lickilicky), `flex`, `punch` (Machamp, Hitmonchan, Pangoro), `kick`
    (Hitmonlee), `lift` (Gurdurr, Conkeldurr), `eat`, `sleep`, `hype`, `run` (`posematch.THEMES`). A
    creature that does the same thing he does reads as a joke between them; one that only stands there reads
    as a sticker. The theme is chosen by hand: a tongue or a punch can't be read reliably from a still.
26. **Same floor as him.** His feet are read from the body landmarks (`posematch.floor_line`: the lowest heel
    or toe, and whether it is inside the picture). When they are in the picture the creature's feet go on
    his floor line, at his soles (the bottom of his silhouette, as the ankle landmarks sit higher), no more
    than a step behind him. When his feet are below the frame, the landmarker still estimates them there, so
    the creature's feet are below the frame too and the frame cuts it, never a creature whose feet stop in
    mid-air above the frame bottom.
27. **Its real height, even when that is short.** In a close shot a partner smaller than him reaches his chest,
    not his eyes: it is not raised to look tall.

## Pixel quality and room for a partner his size (round 7)

Michael on round 6: "Why do these look so low res? Like the licky tongue. Looks like it was just stretched to be
that size. The pixel quality should match." And: on a front double biceps, "you can have Machamp to the side of
me doing a front double bi as well."

28. **A sprite's pixel grid.** About 90 creature pixels across the short side of the photo, the same for every
    creature, so one his size is some 60 pixels tall like a handheld battle sprite. Michael, 29 Nov, sending a
    Lucario sprite: "The pixelation is too fine. It should almost be lower res like this image." (A finer grid,
    200 across, was tried after round 6; the "stretched" look then was blurred edges, which rule 29 fixed.)
29. **Crisp to the last step.** The composite stays lossless (PNG) until the grade, and every JPEG keeps full
    colour resolution (4:4:4, quality 95). Ordinary 4:2:0 JPEGs halve the colour detail, which smears red and
    pink pixel edges like the Lickitung's tongue.
30. **Drawn 2D art only.** The `dream` and `art` poses (and the game sprites) pixelate crisply; the `home`
    poses are soft 3D renders. Michael, 29 Nov, on round 7: "The likitung and the 2d machamps are good, I dont
    like the 3d sprites". No partner, theme or automatic pick uses `home`; only `--pose home` asks for one.
31. **Carry the room on.** When he fills the frame and no partner his size fits, `summon-pose` continues the
    wall and floor beside him (`summon.widen_room`): the strip between him and the plainest edge (one with no
    sign or logo, found by its horizontal strokes) is reflected outward and falls off slightly in brightness,
    and the picture comes out wider, up to square, which Instagram carousels accept. `--room 0.5` asks for it
    on purpose; `--room none` turns it off.

## Small ones and glow on a posing partner (round 8)

Michael on round 8: "Both pikachus dont make sense depth wise and location wise where they are standing.
Furthermore the glow behind them is affecting me in the image as well."

32. **A small partner needs a floor.** A creature under 1 m stands at his feet, its own size, only when his
    feet are in the picture. In a thigh-up shot there is no floor for it, so it is left out rather than
    perched beside his shoulder, and it is never blown up to fill the gap.
33. **A partner's glow is faint.** A posing partner stands in the room's own light: its glow, light pool and
    sparks at 0.3 of the full amount, and none of it on him. A strong glow kept off him leaves a dark ring
    round him, which reads as badly as the glow itself.
34. **Keep the line art.** When a drawing is cut down to sprite pixels, a big pixel that held a fair share of
    dark ink becomes an ink pixel, as a sprite artist would draw it, so the lines inside the body survive
    instead of averaging into grey (his Lucario reference has bold lines inside the body as well as round it).

## Keep every line: sprite or vector (round 9)

Michael on the coarse pixelation of round 9: "These look like they're straight out of a horror movie ...
You've removed their eyeballs and a lot of other things. What I would do is I would convert them to vectors
and then just scale them up from there."

35. **Never shrink a drawing to make pixels.** Shrinking averages away small features (eyes, mouths, lines)
    however carefully it is done. Two finishes keep everything (`summon-pose --finish`):
    - `sprite`: the creature's real game sprite (Black/White, then Diamond/Pearl, then Emerald), hand-drawn
      pixel by pixel, blown up by a whole number with hard edges (`summon.blow_up`). Scaling pixel art by
      nearest neighbour is the pixel-art version of scaling a vector: nothing is lost. This is the look of
      the Lucario sprite he sent.
    - `vector`: the creature's vector drawing (the `dream` SVG), drawn at 2000 pixels tall and only ever
      scaled down, every line kept.
    `pixel` (our own pixelation of the art) stays only for creatures with neither.

## The sprite finish and the composition check (round 10)

Michael on round 10 (sprite and vector finishes side by side): "Sprite 1 is the best, it is the closest to what
we want except its eyes are looking at the camera, build something to track composition like a script, the
others you made them non pixelated so no good".

36. **The sprite finish is the house finish.** `summon-pose` uses `--finish sprite` by default; vector drawings
    are not pixel art and are out. Every handheld era drew each creature again (`bw`, `pt`, `hgss`, `dp`, `gba`,
    `frlg`, `rs`, `crystal`, `front`), often looking another way, so all of them are tried.
37. **Its eyes go where its part says.** A creature that faces him, or does what he does beside him, looks at
    him, never at the camera; one that mirrors his pose (the flexing Machamps) may look at the camera with him.
    Which way a sprite looks is a table, `data/creature-photos/sprite-gaze.json` (pixels can't tell a profile
    from a front-on face reliably), filled in from `stylebrain summon-sprites NAME`. The sprite is mirrored so
    its eyes point at him.
38. **Every take runs the composition check** (`src/stylebrain/composition.py`): whole in frame (feet only
    cut when his are), head in frame, clear of him (at most 6% of it behind him), on his floor, partner size
    0.55 to 1.2 of his height, looks right, faces him, together (at most 12% of the width between them). The
    results are saved beside the picture as `<take>.json` and printed; a take that fails any check ranks
    below every take that passes, and when all fail the room is carried on beside him and the creature is
    tried again a size smaller. A sprite whose gaze isn't in the table is reported as unchecked.

## Not too big (round 11)

Michael on round 11: "These are getting better. But some of the pokemon are huge!"

39. **Its real height, never bigger than him, and never bulkier than him.** A partner is sized at its real
    height against his 1.8 m (no longer raised to at least 0.75 of him), capped at his height. The composition
    check adds `not_huge`: its body's area in the picture is at most 1.2 of his whole body's (the flexing Machamp
    he approved sits near 1.15; a real-size Lickilicky near 2). A take that is too big steps down a size or
    stands a step back (partners may now stand up to 0.17 of the floor depth behind him, where a little of
    them may pass behind him), and the partner size floor in the check is 0.55 of his height.
40. **A failing take gets a second try with more room.** With `--room auto`, any creature whose best take
    fails a check is tried again with the wall carried on beside him (half the width, or to square for a
    tall photo), and keeps whichever take passes more checks (the wider one is saved as `*.room.jpg`).

## It never touches him (round 12)

Michael on round 12 (Lickitung a step behind him, its tongue at his stomach): "Oh my goodness, why does it look
like it's licking me? That's crazy. The size is better, tho..."

41. **A clear gap between its outline and his.** A posing partner is never placed where any of it comes within
    2.5% of the picture's width of him (`summon.plan`), and the composition check adds `no_touch` (at least 2%
    of the width between the two outlines). A tongue, hand or tail that reaches him reads as licking or
    grabbing him. When nothing fits clear of him, the room is carried on beside him, half the width again (or
    to square), then a whole width again.
