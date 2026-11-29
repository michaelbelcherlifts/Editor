import numpy as np

from stylebrain import grade


def test_skin_tone_reads_natural_skin_and_flags_a_tinted_one():
    room = np.tile([[0.2, 0.25, 0.3]], (600, 1))                      # a grey-blue gym wall
    skin = np.tile([[200 / 255, 150 / 255, 120 / 255]], (400, 1))    # hue 22.5 deg, saturation 0.40
    t = grade.skin_tone(np.vstack([room, skin]))
    assert abs(t["skin_hue"] - 22.5) < 0.5 and abs(t["skin_sat"] - 0.4) < 0.01
    assert abs(t["skin_share"] - 0.4) < 0.01 and t["skin_ok"]
    orange = np.tile([[230 / 255, 130 / 255, 60 / 255]], (400, 1))   # pushed orange and saturated: 25 deg, 0.74
    t = grade.skin_tone(np.vstack([room, orange]))
    assert not t["skin_ok"] and t["skin_sat"] > grade.SKIN_SAT[1]
    assert grade.skin_tone(room) is None                              # no skin, no reading
