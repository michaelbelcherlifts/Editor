"""Round 106: a montage that speeds its cutting up toward the end (Alex Eubank's crescendo)."""
from stylebrain.montage import build_up_lengths


def test_round106_build_up_cuts_get_shorter_and_keep_the_song_length():
    gaps = [0.5] * 40                                   # 120 bpm, 40 beats
    pieces = build_up_lengths(gaps)
    assert abs(sum(pieces) - sum(gaps)) < 1e-9          # the montage still ends on the song's last beat
    assert pieces[0] == 2.0 and pieces[-1] == 0.25      # four beats a cut at the start, half a beat at the end
    assert all(a >= b for a, b in zip(pieces, pieces[1:]))   # never slows down again
    assert {2.0, 1.0, 0.5, 0.25} <= set(pieces)


def test_round106_build_up_follows_uneven_beats():
    gaps = [0.4, 0.6] * 10
    pieces = build_up_lengths(gaps)
    assert abs(sum(pieces) - sum(gaps)) < 1e-9
    assert pieces[0] == 2.0                             # 0.4 + 0.6 + 0.4 + 0.6
