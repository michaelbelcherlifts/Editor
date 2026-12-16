"""One edit at a time, his markers kept on disk, and no job that can eat the machine's memory (14 Dec 2026)."""

import json
import re
import sys
from pathlib import Path

import pytest

from stylebrain import machine
from stylebrain import resolve_notes as notes
from stylebrain.edl import EditError
import fake_resolve as fake

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def locked(monkeypatch, tmp_path):
    """The real lock rules, in a scratch home."""
    monkeypatch.delenv("STYLEBRAIN_NO_LOCK", raising=False)
    monkeypatch.setenv("STYLEBRAIN_HOME", str(tmp_path / "home"))
    monkeypatch.chdir(tmp_path)
    return tmp_path


class Manager(fake.Resolve):
    """A Resolve with several projects, where loading one closes the other and drops what was not saved."""

    def __init__(self, projects):
        self.projects = {p.name: p for p in projects}
        super().__init__(projects[0])
        self.log = []

    def LoadProject(self, name):
        if name not in self.projects:
            return None
        self.log.append(("load", name, self.saves))
        self.project = self.projects[name]
        return self.project

    def CreateProject(self, name):
        p = fake.Project()
        p.name = name
        self.projects[name] = p
        self.project = p
        return p


def _project(name, timelines=("v1",)):
    p = fake.Project(fps="30")
    p.name = name
    for t in timelines:
        p.timelines.append(fake.Timeline(t))
    p.current = p.timelines[0]
    return p


# ---- the edit lock ----

def test_a_second_edit_cannot_take_the_machine(locked):
    machine.take("squat-595", "Squat 595 RPE 6")
    with pytest.raises(EditError, match="one edit at a time"):
        machine.take("talking-head", "Squat Talking Head")
    assert machine.read_lock()["edit"] == "squat-595"
    assert "already holds" in machine.take("squat-595")[1]
    with pytest.raises(EditError, match="only that edit releases it"):
        machine.release("talking-head")
    machine.release("squat-595")
    assert machine.take("talking-head")[0]["edit"] == "talking-head"


def test_another_edits_lock_goes_only_with_his_words_and_is_logged(locked):
    machine.take("squat-595")
    machine.release("talking-head", his_ok="move on to the talking head")
    assert machine.read_lock() is None
    log = (machine.home() / "edit-lock.log").read_text()
    assert "move on to the talking head" in log


def test_a_lock_left_for_half_a_day_can_be_taken_over_and_that_is_said(locked):
    lock, _ = machine.take("squat-595")
    lock["seen"] = "2026-12-01T00:00:00Z"
    machine._write(lock)
    _, said = machine.take("talking-head")
    assert "took over" in said and "tell Michael" in said


def test_no_resolve_call_without_the_lock_or_for_the_wrong_edit(locked):
    with pytest.raises(EditError, match="no edit holds the machine"):
        machine.require("squat-595")
    machine.take("squat-595")
    assert machine.require("squat-595")["edit"] == "squat-595"
    with pytest.raises(EditError, match="one edit at a time"):
        machine.require("talking-head")


def test_connect_asks_the_lock_before_it_reaches_for_resolve(locked):
    from stylebrain.resolve_builder import connect
    with pytest.raises(EditError, match="no edit holds the machine"):
        connect("squat-595")


def test_a_build_into_another_edits_resolve_project_is_refused(locked):
    """On 14 Dec the 595 timeline was built into the talking-head project because that was what was open."""
    resolve = Manager([_project("Squat Talking Head"), _project("Squat 595 RPE 6")])
    machine.take("squat-595", "Squat 595 RPE 6")
    with pytest.raises(EditError, match="Nothing was built"):
        machine.check_resolve(resolve)
    resolve.LoadProject("Squat 595 RPE 6")
    machine.check_resolve(resolve)


def test_the_lock_binds_to_the_open_project_the_first_time(locked):
    resolve = Manager([_project("Squat 595 RPE 6"), _project("Other")])
    machine.take("squat-595")
    machine.check_resolve(resolve)
    assert machine.read_lock()["resolve_project"] == "Squat 595 RPE 6"


def test_code_is_not_switched_under_a_running_edit(locked):
    """The speed-up work changed the render code in the checkout two edits were running from."""
    git = locked / ".git"
    git.mkdir()
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    machine.take("squat-595")
    (git / "HEAD").write_text("ref: refs/heads/claude/pipeline-speed\n")
    with pytest.raises(EditError, match="checkout moved"):
        machine.require("squat-595")


# ---- his markers ----

def test_markers_on_every_timeline_are_saved_and_new_ones_flagged(locked):
    p = _project("Squat 595 RPE 6", ("v1 candidates", "v2 your order"))
    resolve = Manager([p])
    p.timelines[0].AddMarker(30, "Blue", "keep", "", 1)
    first = notes.save_markers(resolve)
    assert [m["name"] for m in first["new"]["v1 candidates"]] == ["keep"]
    p.timelines[1].AddMarker(90, "Red", "cut here", "dude is gone", 45)       # on the timeline that is NOT open
    again = notes.save_markers(resolve)
    assert list(again["new"]) == ["v2 your order"] and again["new"]["v2 your order"][0]["note"] == "dude is gone"
    said = notes.markers_text(again)
    assert "NEW" in said and "cut here dude is gone" in said and "v1 candidates" in said
    assert notes.save_markers(resolve)["path"] == again["path"]             # nothing changed: no new file


def test_switching_project_saves_his_markers_and_the_project_first(locked):
    """What lost his markers: a project loaded over unsaved changes. Then he was asked to place them again."""
    squat, talk = _project("Squat 595 RPE 6"), _project("Squat Talking Head")
    resolve = Manager([squat, talk])
    squat.timelines[0].AddMarker(120, "Red", "hook shorter", "", 1)
    did = notes.open_project(resolve, "Squat Talking Head")
    assert resolve.log == [("load", "Squat Talking Head", 1)]               # saved once BEFORE the load
    assert any("saved 1 of his marker(s)" in line for line in did) and did[-1] == "opened 'Squat Talking Head'"
    back = notes.saved_markers("Squat 595 RPE 6")                           # and they can be read with Resolve closed
    assert back["timelines"]["v1"][0]["name"] == "hook shorter"
    assert notes.open_project(resolve, "Squat Talking Head") == ["'Squat Talking Head' is already open"]
    with pytest.raises(EditError, match="did not open"):
        notes.open_project(resolve, "No such project")


def test_no_switch_while_resolve_renders(locked):
    squat = _project("Squat 595 RPE 6")
    squat.rendering = True
    with pytest.raises(EditError, match="rendering"):
        notes.open_project(Manager([squat, _project("Other")]), "Other")


# ---- memory ----

MAC_VM = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                              100000.
Pages active:                           2000000.
Pages inactive:                          200000.
Pages speculative:                        50000.
Pages purgeable:                          10000.
"""


def test_the_macs_own_numbers_are_read():
    assert machine.parse_vm_stat(MAC_VM) == pytest.approx(360000 * 16384 / 1048576)
    assert machine.parse_swapusage("total = 4096.00M  used = 1536.50M  free = 2559.50M  (encrypted)") == 1536.5
    assert machine.parse_swapusage("total = 1.50T  used = 1.02T  free = 0.48T") == pytest.approx(1.02 * 1024 * 1024)
    assert machine.parse_meminfo("MemTotal: 2048 kB\nMemAvailable: 1024 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB")["free_mb"] == 1.0


def test_one_job_gets_a_quarter_of_the_machine_and_never_more_than_24_gb(monkeypatch):
    monkeypatch.delenv(machine.CAP_ENV, raising=False)
    assert machine.limits({"total_mb": 128 * 1024})["cap_mb"] == 24 * 1024
    assert machine.limits({"total_mb": 36 * 1024})["cap_mb"] == 9 * 1024
    monkeypatch.setenv(machine.CAP_ENV, "8")
    assert machine.limits({"total_mb": 128 * 1024})["cap_mb"] == 8 * 1024
    monkeypatch.setenv(machine.CAP_ENV, "500")                              # the limit can be lowered, not lifted
    assert machine.limits({"total_mb": 128 * 1024})["cap_mb"] == 24 * 1024


def test_workers_are_bounded_by_free_memory_and_never_all_cores(monkeypatch):
    monkeypatch.setattr(machine.os, "cpu_count", lambda: 16)
    roomy = {"total_mb": 128 * 1024, "free_mb": 100 * 1024, "swap_mb": 0}
    assert machine.workers(1500, m=roomy) == machine.MAX_WORKERS == 8
    assert machine.workers(1500, ask=3, m=roomy) == 3
    tight = {"total_mb": 128 * 1024, "free_mb": 16 * 1024, "swap_mb": 0}
    assert machine.workers(1500, m=tight) == 1                              # 3.2 GB above the floor: one worker
    assert machine.workers(1500, m={"total_mb": 128 * 1024, "free_mb": 2 * 1024, "swap_mb": 0}) == 1


def test_a_process_tree_is_weighed_with_everything_it_started():
    table = "  10   1  1024\n  11  10  2048\n  12  11  4096\n  99   1 999999\n"
    assert machine.tree_rss_mb(10, table) == 7.0


def test_the_watch_says_why_a_job_must_stop():
    lim = {"cap_mb": 24 * 1024, "floor_mb": 12 * 1024}
    fine = {"total_mb": 128 * 1024, "free_mb": 80 * 1024, "swap_mb": 100}
    assert machine.over(8 * 1024, fine, lim, 100) == ""
    assert "limit for one job" in machine.over(30 * 1024, fine, lim, 100)
    assert "swapping" in machine.over(8 * 1024, {**fine, "swap_mb": 6000}, lim, 100)
    assert "left free" in machine.over(8 * 1024, {**fine, "free_mb": 5 * 1024}, lim, 100)
    assert machine.over(100, {**fine, "free_mb": 5 * 1024}, lim, 100) == ""  # a small job is not blamed for a full machine


def test_a_job_that_grows_past_its_limit_is_stopped_with_all_it_started():
    """A stand-in for the render of 14 Dec: it would run for a minute; the watch ends it in about a second."""
    grown = {"n": 0}

    def read(pid):
        grown["n"] += 1
        return 40 * 1024.0 * (pid is not None), {"total_mb": 128 * 1024, "free_mb": 60 * 1024, "swap_mb": 0}

    with pytest.raises(machine.MemoryStop, match="limit for one job"):
        machine.watched([sys.executable, "-c", "import time; time.sleep(60)"], poll=0.05, read=read)
    assert grown["n"] >= 2


def test_a_real_child_really_is_stopped_at_a_low_limit():
    hog = "b = bytearray(300 * 1024 * 1024)\nimport time\nfor i in range(0, len(b), 4096): b[i] = 1\ntime.sleep(60)"
    with pytest.raises(machine.MemoryStop):
        machine.watched([sys.executable, "-c", hog], max_mb=100, poll=0.2)


def test_an_ordinary_command_runs_as_before():
    done = machine.watched([sys.executable, "-c", "print('ok')"], text=True)
    assert done.returncode == 0 and done.stdout.strip() == "ok"


def test_a_heavy_job_does_not_start_on_a_machine_short_of_memory():
    with pytest.raises(machine.MemoryStop, match="not started"):
        machine.ready(m={"total_mb": 128 * 1024, "free_mb": 6 * 1024, "swap_mb": 0})
    machine.ready(m={"total_mb": 128 * 1024, "free_mb": 60 * 1024, "swap_mb": 0})


def test_every_ffmpeg_call_goes_through_the_watch():
    assert "watched(cmd" in (REPO / "src/stylebrain/media.py").read_text()


def test_no_module_starts_a_pool_without_asking_how_many_workers():
    """`all cores` is how a render fills the machine. Any pool in the editor takes its size from machine.workers()."""
    pools = re.compile(r"ProcessPoolExecutor|ThreadPoolExecutor|multiprocessing\.Pool|\bPool\(|cpu_count\(\)")
    for path in sorted((REPO / "src/stylebrain").glob("*.py")):
        if path.name == "machine.py":
            continue
        text = path.read_text()
        if pools.search(text):
            assert "machine.workers(" in text or "from .machine import workers" in text, \
                f"{path.name} starts workers without machine.workers(): bound them by free memory"


def test_the_commands_are_there(locked, capsys):
    from stylebrain.cli import main
    main(["edit-lock", "take", "squat-595", "--resolve", "Squat 595 RPE 6"])
    main(["edit-lock"])
    main(["machine"])
    main(["workers", "--ask", "2"])
    out = capsys.readouterr().out
    assert "'squat-595' now holds the machine" in out and "one job may use" in out and out.strip().splitlines()[-1] in ("1", "2")
    main(["run-capped", "--edit", "squat-595", "--", sys.executable, "-c", "print(1)"])
    with pytest.raises(SystemExit):
        main(["run-capped", "--edit", "talking-head", "--", sys.executable, "-c", "print(1)"])
    main(["edit-lock", "release", "squat-595"])
    assert json.loads((machine.home() / "edit-lock.log").read_text().splitlines()[-1])["event"] == "release"
