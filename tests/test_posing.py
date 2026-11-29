import pytest

np = pytest.importorskip("numpy")

from stylebrain import bodypose as B  # noqa: E402
from stylebrain import posing as P  # noqa: E402

VTT = """WEBVTT
Kind: captions
Language: en

00:00:10.000 --> 00:00:12.000 align:start position:0%
okay<00:00:10.400><c> gentlemen</c><00:00:10.900><c> front</c><00:00:11.300><c> double</c><00:00:11.600><c> biceps</c>

00:00:12.000 --> 00:00:12.010 align:start position:0%
okay gentlemen front double biceps

00:00:20.000 --> 00:00:22.000 align:start position:0%
quarter turn<00:00:20.500><c> rear</c><00:00:20.800><c> lat</c><00:00:21.000><c> spread</c>

00:00:31.000 --> 00:00:33.000
abdominals and thighs please

00:00:40.000 --> 00:00:42.000
most muscular
"""


def test_judges_calls_are_read_from_captions_once_each():
    got = P.calls(VTT)
    assert [p for _, p in got] == ["front_double_biceps", "rear_lat_spread", "abs_and_thigh", "most_muscular"]
    assert abs(got[0][0] - 10.9) < 0.01 and abs(got[1][0] - 20.5) < 0.01


def skeleton(rng, arms="down", yaw=0.0):
    """A rough standing body in MediaPipe's 3D layout (metres, y down, z away from the camera)."""
    w = np.zeros((33, 3))
    w[B.L_HIP], w[B.R_HIP] = (0.1, 0, 0), (-0.1, 0, 0)
    w[B.L_SHOULDER], w[B.R_SHOULDER] = (0.2, -0.5, 0), (-0.2, -0.5, 0)
    w[B.NOSE] = (0, -0.7, -0.1)
    for s, e, wr, side in ((B.L_SHOULDER, B.L_ELBOW, B.L_WRIST, 1), (B.R_SHOULDER, B.R_ELBOW, B.R_WRIST, -1)):
        if arms == "down":
            w[e] = w[s] + (0.02 * side, 0.28, 0)
            w[wr] = w[e] + (0.0, 0.26, 0)
        else:                                       # double biceps: elbows out level, forearms up
            w[e] = w[s] + (0.28 * side, 0, 0)
            w[wr] = w[e] + (0.0, -0.26, 0)
    w[B.L_KNEE], w[B.R_KNEE] = (0.1, 0.45, 0), (-0.1, 0.45, 0)
    w[B.L_ANKLE], w[B.R_ANKLE] = (0.1, 0.9, 0), (-0.1, 0.9, 0)
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    w = w @ np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]).T
    img = np.zeros((33, 4))
    img[:, 0] = 0.5 - w[:, 0] * 0.4
    img[:, 1] = 0.5 + w[:, 1] * 0.4
    img[:, 3] = 0.9
    return img, w + rng.normal(0, 0.005, w.shape)


def test_features_do_not_depend_on_where_the_camera_is_but_see_which_way_he_faces():
    rng = np.random.default_rng(0)
    front = P.features(*skeleton(rng, "up", 0))
    turned = P.features(*skeleton(rng, "up", 35))
    other = P.features(*skeleton(rng, "down", 0))
    arms = slice(0, 16)
    assert np.abs(np.subtract(front[arms], turned[arms])).max() < 0.08
    assert np.abs(np.subtract(front[arms], other[arms])).max() > 0.3
    _, yaw0 = P.body_frame(skeleton(rng, "up", 0)[1])
    _, yaw180 = P.body_frame(skeleton(rng, "up", 180)[1])
    assert abs(yaw0) < 10 and abs(abs(yaw180) - 180) < 10


def test_held_poses_find_the_hit_and_skip_a_short_flicker():
    t = np.arange(0, 10, 0.2)
    labels = ["transition"] * 10 + ["front_double_biceps"] * 15 + ["side_chest"] * 2 + ["transition"] * 3 + ["most_muscular"] * 20
    sure = np.full(len(t), 0.9)
    move = np.where(np.arange(len(t)) % 25 < 12, 2.0, 0.1)
    move[:10] = 2.0
    move[10:13] = 1.0
    holds = P.held_poses(t, labels, sure, move)
    assert [h.pose for h in holds] == ["front_double_biceps", "most_muscular"]
    assert holds[0].start == 2.0 and holds[0].hit >= 2.4
    assert all(h.seconds >= P.SHORTEST for h in holds)


def test_model_runs_on_numpy_alone():
    m = P.Model({"labels": ["a", "b"], "mean": [0, 0], "scale": [1, 1],
                 "layers": [[[[1, 0], [0, 1]], [0, 0]], [[[2, 0], [0, 2]], [0, 0]]]})
    p = m.probabilities([[3.0, 0.0]])
    assert p.shape == (1, 2) and p[0, 0] > 0.99


def test_forest_model_runs_on_numpy():
    # One tree: feature 0 at or below 0 goes to a leaf all "a", else a leaf 3/4 "b".
    tree = {"feature": [0, -1, -1], "threshold": [0.0, -2, -2], "left": [1, -1, -1], "right": [2, -1, -1],
            "value": [[], [[0, 1.0]], [[0, 0.25], [1, 0.75]]]}
    m = P.Model({"labels": ["a", "b"], "mean": [0, 0], "scale": [1, 1], "trees": [tree, tree]})
    p = m.probabilities(np.array([[-1.0, 5.0], [2.0, 0.0]]))
    assert np.allclose(p, [[1, 0], [0.25, 0.75]])
