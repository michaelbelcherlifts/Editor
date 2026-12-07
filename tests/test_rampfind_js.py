"""Round 100: rampfind.js tells 24 fps footage on a 30 fps timeline from slow motion."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "data" / "technique-research" / "rampfind.js"

SCRIPT = """
global.window = global; global.document = { querySelectorAll: () => [] };
require(%s);
const rows = gap => { const fr = []; let t = 0, k = 0; while (t < 30) { t += gap(t, k); k++; fr.push([+t.toFixed(4), 5 + Math.sin(k)]); } return fr; };
const pick = r => ({ pulldown: r.pulldown, doubled: r.doubled.length, note: !!r.note });
console.log(JSON.stringify({
  pulldown: pick(rfana(rows((t, k) => (k %% 4 === 3 ? 2 : 1) / 30))),
  clean: pick(rfana(rows(() => 1 / 30))),
  slowmo: pick(rfana(rows(t => (t > 5 && t < 8 ? 2 : 1) / 30))),
}));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_round100_pulldown_is_not_slow_motion():
    out = subprocess.run(["node", "-e", SCRIPT % json.dumps(str(JS))], capture_output=True, text=True, check=True)
    r = json.loads(out.stdout)
    assert r["pulldown"] == {"pulldown": True, "doubled": 0, "note": True}
    assert r["clean"] == {"pulldown": False, "doubled": 0, "note": False}
    assert r["slowmo"]["pulldown"] is False and r["slowmo"]["doubled"] == 1
