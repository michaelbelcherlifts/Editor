"""The research kit keeps avsync's cut times whole and runs a video in one call (kit.batch)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "data" / "technique-research" / "kit.js"

SCRIPT = """
global.window = global; const ls = {}; global.localStorage = ls;
global.document = { title: 'Big lift - YouTube', querySelectorAll: () => [{ duration: 20.04 }], querySelector: () => null };
global.location = { pathname: '/shorts/abc123', search: '', href: 'https://www.youtube.com/shorts/abc123?x=1' };
global.__av = {};
global.avsync = () => { setTimeout(() => { __av.done = true; }, 300); };
global.avana = () => ({ cutTimes: [1, 2, 3, 4, 5, 6, 7, 8.5], cutOnOnset1f: 0.2 });
require(%s);
(async () => {
  const p = await kit.batch(['avsync'], 5, 10);
  const v = JSON.parse(kit.dump()).videos.abc123;
  console.log(JSON.stringify({ p: p.slice(0, 20), cuts: v.cuts, title: v.title, seconds: v.seconds, folded: v.avsync.sync.cutTimes }));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_batch_keeps_cut_times_whole():
    out = subprocess.run(["node", "-e", SCRIPT % json.dumps(str(JS))], capture_output=True, text=True, check=True, timeout=30)
    r = json.loads(out.stdout)
    assert r["p"].startswith('{"id":"abc123"')
    assert r["cuts"] == [1, 2, 3, 4, 5, 6, 7, 8.5]
    assert r["title"] == "Big lift" and r["seconds"] == 20.0
    assert r["folded"]["n"] == 8
