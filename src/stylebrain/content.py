"""The content plan: idea backlog, series, calendar, weekly plans, shoot lists and calls to action.

Everything lives in one file, `library/content/plan.json`, which is not committed:
the plan is Michael's. Nothing here posts anything. A post moves to "posted" only
when he says he posted it.

Two kinds of record:

- An **idea** is one piece of content: a title, a pillar, a hook, a format, what
  to film and where. Its status follows production: idea, planned, recorded,
  edited, approved, posted, measured.
- A **post** puts an idea on a date, on one or more platforms, with a call to
  action. Its status is proposed (in a weekly plan he has not approved),
  planned, posted, measured or dropped.

A weekly plan is proposed from the backlog by pillar mix and target volume, and
only becomes the calendar when he approves it.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import math
from pathlib import Path

from .edl import EditError

STATUSES = ["idea", "planned", "recorded", "edited", "approved", "posted", "measured"]
POST_STATUSES = ["proposed", "planned", "posted", "measured", "dropped"]

# Where each format goes by default. A reel is cut once and posted to all three.
FORMATS = {
    "reel": ["instagram", "tiktok", "youtube-shorts", "facebook"],
    "long-form": ["youtube"],
    "carousel": ["instagram", "tiktok"],
    "story": ["instagram"],
    "photo": ["instagram"],
}

PILLARS = {
    "strength": {"name": "Strength first", "weight": 0.5,
                 "job": "Proof and identity: PRs, training, the cues that work. Teaching clips lead to coaching."},
    "run": {"name": "The lifter who can run", "weight": 0.2,
            "job": "The twist that sets him apart; the stakes are 'will the big guy hold up?'"},
    "humour": {"name": "Humour", "weight": 0.2,
               "job": "Reach and shares: the anti-hybrid joke, powerlifting POVs."},
    "life": {"name": "The cool guy life around it", "weight": 0.1,
             "job": "Personality: Army life, guns, lock picking, FPV drones, food. A lifting angle in every hook."},
}

# Calls to action. Not every post gets one: "none" is a planned choice too.
CTAS = {
    "none": "No ask. Let the video do the work.",
    "follow": "Ask for a follow, tied to the next episode or the series.",
    "comment": "Ask a question people will want to answer or argue with.",
    "send": "Ask them to send it to the friend it is about.",
    "save": "Ask them to save it for their next session.",
    "coaching": "Point to coaching: link in bio (nospotter.com), or in the description on YouTube.",
    "long-form": "Point to the full video, only when it adds something.",
}

DEFAULT_SERIES = {
    "mid-at-both": {"name": "Mid at both?",
                    "premise": "Each episode tests one claim about lifters who run. Stake, attempt, twist, verdict."},
    "strong-vs-runner": {"name": "Strong guy vs runner",
                         "premise": "Head-to-heads where each side picks the event. Scoreboard and a loser's forfeit."},
    "one-cue": {"name": "One cue", "premise": "One cue per episode that fixes one lift, shown before and after."},
}

def _policy() -> dict:
    """His distribution policy (`library/knowledge/distribution.json`), so volume has one home."""
    try:
        from .knowledge import ROOT as _K
        return json.loads((_K / "distribution.json").read_text())
    except (OSError, ValueError):
        return {}


DEFAULT_SETTINGS = {
    # per week; 0.5 = every other week. His number (10 reels from week 2, 28 Nov 2026) is in the policy file.
    "volume": {"reel": 7, "carousel": 1, "long-form": 0.5} | _policy().get("volume", {}).get("per_week", {}),
    "pillars": {k: v["weight"] for k, v in PILLARS.items()},
    "coaching_per_week": 2,   # most posts that point to coaching in one week
    "no_cta_share": 0.3,      # at least this share of posts carry no ask
    "film_days_before": 2,    # a shoot list says to film this many days before posting
    "facebook_reels": True,   # reels also go to Facebook (added to older posts when they are prepared)
}

# A bet: what each post tests, stated before it is posted, so results can be scored
# the way a trade is (Michael's "day trading" framing). Tags are set by rule or
# before seeing numbers, never after.
BET_FIELDS = ("hook_type", "topic", "pace", "goal", "bet", "intent")
GOALS = {"reach": "travel: sends and reach", "follows": "convert: follows and saves"}
PACES = {"fast": "11 to 15 s, a change every 1 to 2 s", "steady": "21 s or more, taught or told"}
DEFAULT_SETTINGS["hit_reach"] = 31700          # top fifth of his 2026 reels by reach
DEFAULT_SETTINGS["follow_target"] = 1.0        # follows per 1,000 reached; his 2026 median was 0.34
DEFAULT_SETTINGS["share_target"] = 10.0        # shares per 1,000 reached; 78% of his reels above it were hits

# Stories, every day (Michael, 28 Nov 2026). Each weekday has a theme that feeds a
# series or a pillar; a day with a post also gets that post shared and a sticker on it.
# Stories keep people who already follow warm; coaching asks go here, not on reels.
# Brackets are his real numbers or choices, never invented.
DEFAULT_STORY_DAYS = {
    "mon": {"theme": "Training day",
            "frames": [("behind", "Top set of the day, raw clip, no edit", "Quiz: which cue fixed it? [3 cues]")]},
    "tue": {"theme": "Run day",
            "frames": [("behind", "Watch screenshot after the run: [distance], [pace]",
                        "Poll: guess my pace. Faster than you think / No way")]},
    "wed": {"theme": "A normal day",
            "frames": [("behind", "One slice of a normal day (only what is fine to share from work)",
                        "Emoji slider on the most powerlifter part of it")]},
    "thu": {"theme": "Send me your lifts",
            "frames": [("question", "Send me your lift. Best ones end up in Lifter Reacts",
                        "Question box: drop your lift and what you think went wrong")]},
    "fri": {"theme": "Food",
            "frames": [("behind", "What I ate today: [calories] kcal, [protein] g protein",
                        "Emoji slider: how hungry does this make you")]},
    "sat": {"theme": "Cool guy Saturday",
            "frames": [("behind", "Behind the scenes: range, lock picking, drone or ruck, whatever today was",
                        "Poll: what should I try next? [a] / [b]")]},
    "sun": {"theme": "Weekly check-in",
            "frames": [("physique", "Same mirror, same light, same pose as last Sunday. [bodyweight] lb, week [n] of the [bulk/cut]",
                        "None: the photo is the post"),
                       ("behind", "Best lift of the week and what's next: [n] weeks to PR day",
                        "Countdown sticker: PR day")]},
}
STORY_KINDS = ("share", "poll", "question", "quiz", "coaching", "behind", "physique")

# Batch filming (Michael, 28 Nov 2026): one sitting on Sunday films about 70% of the
# week; trend one-offs (ideas marked "one_off") are filmed when they come up, and
# long-form gets its own shoot. Minutes are a planning guess per piece, setup included.
DEFAULT_SETTINGS["batch"] = {"day": "sun", "hours": 4, "share": 0.7,
                             "minutes": {"reel-fast": 15, "reel-steady": 25, "carousel": 15, "photo": 5}}

READINESS = {"approved": 0, "edited": 1, "recorded": 2, "planned": 3, "idea": 3}

# The recording guide (PRD W7.9): long-form filmed so it cuts into shorts.
RECORDING_GUIDE = [
    "Say each key point as one standalone sentence; never 'like I said earlier'.",
    "Restate the topic before each segment so a clip can start there.",
    "Keep your face and the lift in the centre third, so a 9:16 crop works.",
    "Film the payoff on purpose: the rep, the time on the watch, the reaction.",
    "Leave real reactions in. Start talking on the first frame, no greeting.",
]

DEFAULT_SHOTS = {
    "reel": ["Hook shot: the payoff or a face close to camera, moving on frame 1",
             "The attempt or the demo, centre third", "The payoff, held long enough to read"],
    "long-form": ["Cold open: the strongest moment", "Each segment opens with its topic restated",
                  "B-roll of every noun you mention", "The payoff, filmed from two angles"],
    "carousel": ["Cover photo with the hook as text space", "One clean photo per slide"],
    "story": ["Vertical phone clip"],
    "photo": ["Vertical photo"],
}


def root(base: str | Path = ".") -> Path:
    return Path(base) / "library" / "content"


def parse_date(text: str | dt.date) -> dt.date:
    if isinstance(text, dt.date):
        return text
    t = text.strip().lower()
    today = dt.date.today()
    if t == "today":
        return today
    if t in ("this-week", "this week"):
        return monday_of(today)
    if t in ("next-week", "next week"):
        return monday_of(today) + dt.timedelta(days=7)
    try:
        return dt.date.fromisoformat(t)
    except ValueError:
        raise EditError(f"not a date: {text!r} (use YYYY-MM-DD, today, this-week or next-week)") from None


def monday_of(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=day.weekday())


def quotas(n: int, weights: dict[str, float]) -> dict[str, int]:
    """Split n slots by weight, largest remainder first."""
    total = sum(weights.values()) or 1
    raw = {k: n * w / total for k, w in weights.items()}
    out = {k: math.floor(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: (-(raw[k] - out[k]), -weights[k]))[: n - sum(out.values())]:
        out[k] += 1
    return out


def count_this_week(per_week: float, monday: dt.date) -> int:
    """How many of a format fall in this week, so 0.5 a week lands every other week."""
    n = monday.toordinal() // 7
    return math.floor((n + 1) * per_week + 1e-9) - math.floor(n * per_week + 1e-9)


class Plan:
    def __init__(self, base: str | Path = "."):
        self.path = root(base) / "plan.json"
        if self.path.exists():
            self.data = json.loads(self.path.read_text())
        else:
            self.data = {"settings": json.loads(json.dumps(DEFAULT_SETTINGS)),
                         "series": json.loads(json.dumps(DEFAULT_SERIES)), "ideas": [], "posts": []}
        self.data.setdefault("settings", {})
        for k, v in DEFAULT_SETTINGS.items():
            self.data["settings"].setdefault(k, v)

    # ----- storage
    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2) + "\n")

    @property
    def settings(self) -> dict:
        return self.data["settings"]

    @property
    def ideas(self) -> list[dict]:
        return self.data["ideas"]

    @property
    def posts(self) -> list[dict]:
        return self.data["posts"]

    def _next_id(self, prefix: str, items: list[dict]) -> str:
        nums = [int(x["id"][1:]) for x in items if x["id"][1:].isdigit()]
        return f"{prefix}{max(nums, default=0) + 1}"

    def idea(self, idea_id: str) -> dict:
        for i in self.ideas:
            if i["id"] == idea_id:
                return i
        raise EditError(f"no idea {idea_id!r}")

    def post(self, post_id: str) -> dict:
        for p in self.posts:
            if p["id"] == post_id:
                return p
        raise EditError(f"no post {post_id!r}")

    # ----- ideas and series
    def add_idea(self, title: str, pillar: str, *, format: str = "reel", hook: str | None = None,
                 series: str | None = None, cta: str | None = None, source: str = "own",
                 location: str | None = None, shots: list[str] | None = None, note: str | None = None,
                 score: float | None = None, draft: str | None = None, status: str = "idea",
                 hold: str | None = None, **bet) -> dict:
        self._check(pillar=pillar, format=format, cta=cta, series=series, status=status)
        self._check_bet(bet)
        idea = {"id": self._next_id("i", self.ideas), "title": title, "pillar": pillar, "format": format,
                "hook": hook, "series": series, "episode": None, "cta": cta, "source": source,
                "location": location or "anywhere", "shots": shots or [], "note": note, "score": score,
                "draft": draft, "status": status, "hold": hold, "added": dt.date.today().isoformat(),
                **{k: bet.get(k) for k in BET_FIELDS}}
        if series:
            idea["episode"] = 1 + max((int(i["episode"] or 0) for i in self.ideas if i.get("series") == series), default=0)
        self.ideas.append(idea)
        return idea

    def import_ideas(self, items: list[dict], source: str | None = None) -> list[dict]:
        """Ideas from trend reports, clip candidates, analytics or his notes (JSON list)."""
        out = []
        for it in items:
            it = dict(it)
            if source:
                it.setdefault("source", source)
            title, pillar = it.pop("title", None), it.pop("pillar", None)
            if not title or not pillar:
                raise EditError(f"each idea needs a title and a pillar: {it}")
            allowed = {"format", "hook", "series", "cta", "source", "location", "shots", "note", "score",
                       "draft", "status", "hold", *BET_FIELDS}
            out.append(self.add_idea(title, pillar, **{k: v for k, v in it.items() if k in allowed}))
        return out

    def set_idea(self, idea_id: str, **fields) -> dict:
        idea = self.idea(idea_id)
        self._check(**{k: v for k, v in fields.items() if k in ("pillar", "format", "cta", "series", "status")})
        self._check_bet(fields)
        for k, v in fields.items():
            if k not in idea and k not in ("hold", "one_off") and k not in BET_FIELDS:
                raise EditError(f"ideas have no field {k!r} (fields: {', '.join(idea)})")
            if k == "score" and v is not None:
                v = float(v)
            if k == "episode" and v is not None:
                try:
                    v = int(v)
                except (TypeError, ValueError):
                    raise EditError(f"episode is a whole number, not {v!r}")
            if k == "one_off" and isinstance(v, str):
                if v.lower() not in ("true", "false", "yes", "no", "1", "0"):
                    raise EditError(f"one_off is true or false, not {v!r}")
                v = v.lower() in ("true", "yes", "1")
            if k == "shots" and isinstance(v, str):
                v = [s.strip() for s in v.split(";") if s.strip()]
            idea[k] = v
        return idea

    def add_note(self, idea_id: str, text: str) -> dict:
        """Add a sentence to the end of an idea's note (research re-checks, dated evidence)."""
        idea = self.idea(idea_id)
        text = text.strip()
        if not text:
            raise EditError("nothing to add to the note")
        old = (idea.get("note") or "").rstrip()
        idea["note"] = f"{old} {text}" if old else text
        return idea

    def _check_bet(self, bet: dict) -> None:
        extra = set(bet) - set(BET_FIELDS) - {"pillar", "format", "cta", "series", "status", "title", "hook", "source",
                                              "location", "shots", "note", "score", "draft", "hold", "episode",
                                              "one_off"}
        if extra:
            raise EditError(f"unknown field(s) {', '.join(sorted(extra))}")
        if bet.get("goal") is not None and bet["goal"] not in GOALS:
            raise EditError(f"unknown goal {bet['goal']!r} (goals: {', '.join(GOALS)})")
        if bet.get("intent") is not None:
            from . import intent as lenses
            if bet["intent"] not in lenses.names():
                raise EditError(f"unknown intent {bet['intent']!r} (intents: {', '.join(lenses.names())})")
        if bet.get("pace") is not None and bet["pace"] not in PACES:
            raise EditError(f"unknown pace {bet['pace']!r} (paces: {', '.join(PACES)})")
        if bet.get("hook_type") is not None:
            from .story import HOOK_TYPES
            if bet["hook_type"] not in HOOK_TYPES:
                raise EditError(f"unknown hook type {bet['hook_type']!r} (types: {', '.join(HOOK_TYPES)})")

    def intent_of(self, idea: dict, cta: str | None = None) -> tuple[str, bool]:
        """The lens a post is made for, and whether it was set by hand. When it was not, it is read
        from what is known: a coaching ask is a coaching video, a goal of reach or follows is that lens,
        anything else is the default lens."""
        from . import intent as lenses
        if idea.get("intent"):
            return idea["intent"], True
        if (cta or idea.get("cta")) == "coaching":
            return "coaching", False
        if idea.get("goal") in lenses.names():
            return idea["goal"], False
        return lenses.DEFAULT, False

    def intent_mix(self, monday: str | dt.date) -> dict:
        """How a week's posts split by intent, and which posts had theirs read from other tags."""
        from . import intent as lenses
        monday = monday_of(parse_date(monday))
        rows = self.rows(monday, 7)
        mix = {name: 0 for name in lenses.names()}
        for r in rows:
            mix[r["intent"]] += 1
        notes = []
        unset = [r["post"] for r in rows if not r["intent_set"]]
        if unset:
            notes.append(f"{len(unset)} of {len(rows)} posts have no intent set (read from their goal or ask): "
                         + ", ".join(unset) + ". Set one with `idea-set ID --set intent=NAME`.")
        if rows and len({r["intent"] for r in rows}) == 1:
            notes.append(f"every post this week is a {rows[0]['intent']} video")
        return {"week": monday.isoformat(), "posts": len(rows), "mix": mix, "notes": notes,
                "rows": [{"post": r["post"], "date": r["date"], "title": r["title"], "intent": r["intent"],
                          "set": r["intent_set"]} for r in rows]}

    def bet_line(self, idea: dict) -> str:
        """The stated expectation for an idea, from its tags."""
        if idea.get("bet"):
            return idea["bet"]
        if not idea.get("goal"):
            return ""
        st = self.settings
        want = (f"reach {st['hit_reach']:,} or {st['share_target']:g} shares per 1,000" if idea["goal"] == "reach"
                else f"{st['follow_target']:g} follows per 1,000 reached")
        tags = ", ".join(x for x in [idea.get("hook_type") and f"{idea['hook_type']} hook",
                                     idea.get("topic"), idea.get("pace")] if x)
        return f"{tags}: expect {want}"

    def bets(self) -> dict:
        """Score every measured post against its bet, and each tag value across posts. Too few posts make no rule."""
        st = self.settings
        scored = []
        for p in self.posts:
            r = p.get("results") or {}
            reach = r.get("reach") or r.get("reached") or r.get("views")
            if p["status"] != "measured" or not reach:
                continue
            i = self.idea(p["idea"])
            shares = 1000 * r.get("shares", r.get("sends", 0)) / reach
            follows = 1000 * r.get("follows", 0) / reach
            hit_reach = reach >= st["hit_reach"] or shares >= st["share_target"]
            hit_follows = follows >= st["follow_target"]
            won = {"reach": hit_reach, "follows": hit_follows}.get(i.get("goal") or "", None)
            scored.append({"post": p["id"], "title": i["title"], "date": p["date"], "goal": i.get("goal"),
                           "bet": self.bet_line(i), "reach": reach, "shares_per_k": round(shares, 2),
                           "follows_per_k": round(follows, 2), "won": won,
                           **{k: i.get(k) for k in ("hook_type", "topic", "pace", "pillar")}})
        by: dict[str, dict] = {}
        for dim in ("hook_type", "topic", "pace", "pillar", "goal"):
            groups: dict[str, list[dict]] = {}
            for s in scored:
                if s.get(dim):
                    groups.setdefault(s[dim], []).append(s)
            by[dim] = {k: {"posts": len(v), "won": sum(1 for s in v if s["won"]),
                           "hit_rate": round(sum(1 for s in v if s["reach"] >= st["hit_reach"]) / len(v), 2),
                           "follows_per_k": round(sum(s["follows_per_k"] for s in v) / len(v), 2),
                           "enough": len(v) >= 5}
                       for k, v in sorted(groups.items())}
        open_bets = [{"post": p["id"], "date": p["date"], "title": self.idea(p["idea"])["title"],
                      "bet": self.bet_line(self.idea(p["idea"]))}
                     for p in self._live_posts() if p["status"] in ("proposed", "planned", "posted")
                     and self.idea(p["idea"]).get("goal")]
        return {"scored": scored, "by": by, "open": open_bets}

    def add_series(self, key: str, name: str, premise: str) -> None:
        self.data["series"][key] = {"name": name, "premise": premise}

    def series_view(self) -> list[dict]:
        out = []
        for key, s in self.data["series"].items():
            eps = sorted((i for i in self.ideas if i.get("series") == key), key=lambda i: i["episode"] or 0)
            out.append({"key": key, **s, "episodes": [
                {"episode": i["episode"], "id": i["id"], "title": i["title"], "status": i["status"],
                 "date": self._first_date(i["id"])} for i in eps]})
        return out

    def _check(self, pillar=None, format=None, cta=None, series=None, status=None) -> None:
        if pillar is not None and pillar not in self.settings["pillars"]:
            raise EditError(f"unknown pillar {pillar!r} (pillars: {', '.join(self.settings['pillars'])})")
        if format is not None and format not in FORMATS:
            raise EditError(f"unknown format {format!r} (formats: {', '.join(FORMATS)})")
        if cta is not None and cta not in CTAS:
            raise EditError(f"unknown call to action {cta!r} (choices: {', '.join(CTAS)})")
        if series is not None and series not in self.data["series"]:
            raise EditError(f"unknown series {series!r}; add it with series-add first "
                            f"(series: {', '.join(self.data['series']) or 'none'})")
        if status is not None and status not in STATUSES:
            raise EditError(f"unknown status {status!r} (statuses: {', '.join(STATUSES)})")

    # ----- posts
    def _live_posts(self) -> list[dict]:
        return [p for p in self.posts if p["status"] != "dropped"]

    def _first_date(self, idea_id: str) -> str | None:
        dates = [p["date"] for p in self._live_posts() if p["idea"] == idea_id]
        return min(dates) if dates else None

    def schedule(self, idea_id: str, date: str | dt.date, *, platforms: list[str] | None = None,
                 cta: str | None = None, status: str = "planned", auto: bool = False) -> dict:
        idea = self.idea(idea_id)
        self._check(cta=cta)
        post = {"id": self._next_id("p", self.posts), "idea": idea_id, "date": parse_date(date).isoformat(),
                "format": idea["format"], "platforms": platforms or FORMATS[idea["format"]],
                "cta": cta or idea.get("cta") or "none", "status": status, "url": None, "results": {}, **({"auto": True} if auto else {})}
        self.posts.append(post)
        if status == "planned" and idea["status"] == "idea":
            idea["status"] = "planned"
        return post

    def set_post(self, post_id: str, *, date=None, cta=None, platforms=None, status=None) -> dict:
        post = self.post(post_id)
        if date is not None:
            post["date"] = parse_date(date).isoformat()
        if cta is not None:
            self._check(cta=cta)
            post["cta"] = cta
        if platforms is not None:
            post["platforms"] = platforms
        if status is not None:
            if status not in POST_STATUSES:
                raise EditError(f"unknown post status {status!r} (statuses: {', '.join(POST_STATUSES)})")
            post["status"] = status
            idea = self.idea(post["idea"])
            if status in ("posted", "measured") and STATUSES.index(idea["status"]) < STATUSES.index(status):
                idea["status"] = status
        return post

    def record_result(self, post_id: str, url: str | None = None, platform: str | None = None, **results) -> dict:
        """He posted it (by hand). Record the link and any numbers, per platform when he names one."""
        post = self.post(post_id)
        clean = {k: float(v) for k, v in results.items() if v is not None}
        if platform:
            if platform not in post["platforms"]:
                raise EditError(f"{post_id} is not planned for {platform} (platforms: {', '.join(post['platforms'])})")
            if url:
                post.setdefault("urls", {})[platform] = url
                post["url"] = post["url"] or url
            if clean:
                post.setdefault("by_platform", {}).setdefault(platform, {}).update(clean)
                totals: dict[str, float] = {}
                for nums in post["by_platform"].values():
                    for k, v in nums.items():
                        totals[k] = totals.get(k, 0.0) + v
                post["results"] = totals
        else:
            if url:
                post["url"] = url
            post["results"].update(clean)
        self.set_post(post_id, status="measured" if clean else "posted")
        return post

    def import_social(self, package: dict, reel_post: str) -> list[dict]:
        """Place a carousel, image and story package (library/social/NAME/package.json) around a reel's post date."""
        reel = self.post(reel_post)
        reel_idea = self.idea(reel["idea"])
        base = dt.date.fromisoformat(reel["date"])
        made = []
        for item in package.get("posts", []):
            files = item.get("files") or []
            if item.get("format") == "cover":
                if files:
                    reel_idea["note"] = "; ".join(x for x in [reel_idea.get("note"), "cover: " + ", ".join(files)] if x)
                continue
            caption = (item.get("caption") or package.get("name") or "social post").strip()
            title = caption.splitlines()[0][:80]
            note = "; ".join(x for x in [item.get("notes"),
                                         f"sticker: {item['sticker']}" if item.get("sticker") else None,
                                         f"from social package {package.get('name', '?')}",
                                         f"time {item['suggested_time']}" if item.get("suggested_time") else None,
                                         "files: " + ", ".join(files) if files else None] if x)
            idea = self.add_idea(title, reel_idea["pillar"], format=item.get("format", "carousel"), hook=caption,
                                 cta=item.get("cta"), source="social", note=note,
                                 draft=files[0] if files else None, status="edited")
            day = base + dt.timedelta(days=math.floor(float(item.get("suggested_day", 0))))
            made.append(self.schedule(idea["id"], day, cta=item.get("cta")))
        return made

    # ----- weekly plan
    def propose_week(self, monday: str | dt.date) -> dict:
        """Fill a week from the backlog by target volume and pillar mix. Proposed only: nothing is final until approved."""
        monday = monday_of(parse_date(monday))
        days = [monday + dt.timedelta(days=d) for d in range(7)]
        week = {d.isoformat() for d in days}
        # Replace any earlier proposal for this week; keep what he already approved.
        # Hand-placed proposals (dated trend ideas, his own picks) stay.
        self.data["posts"] = [p for p in self.posts
                              if not (p["status"] == "proposed" and p.get("auto") and p["date"] in week)]
        taken = {p["idea"] for p in self._live_posts()}
        shortfalls, made = [], []
        for offset, (fmt, per_week) in enumerate(self.settings["volume"].items()):
            have = [p for p in self._live_posts() if p["date"] in week and p["format"] == fmt]
            n = count_this_week(float(per_week), monday) - len(have)
            if n <= 0:
                continue
            pool = [i for i in self.ideas if i["format"] == fmt and i["id"] not in taken and not i.get("hold")
                    and i["status"] in ("idea", "planned", "recorded", "edited", "approved")]
            busy = {dt.date.fromisoformat(p["date"]).weekday() for p in have}
            # Series with a fixed weekday get their next episode on that day first.
            for key, wd in (self.series_days(monday) if fmt == "reel" else {}).items():
                if n <= 0 or wd in busy:
                    continue
                eps = sorted((i for i in pool if i.get("series") == key), key=lambda i: i["episode"] or 0)
                if not eps:
                    shortfalls.append(f"series {key}: no episode ready for {days[wd]:%a %d %b}")
                    continue
                made.append(self.schedule(eps[0]["id"], days[wd], status="proposed", auto=True))
                taken.add(eps[0]["id"]); pool.remove(eps[0]); busy.add(wd); n -= 1
            # The rest of a weekday series waits for its day in later weeks.
            dayed = set(self.series_days(monday)) | {k for k, v in self.data["series"].items() if v.get("day")}
            pool = [i for i in pool if i.get("series") not in dayed] if fmt == "reel" else pool
            if n <= 0:
                continue
            free = [d for d in range(7) if d not in busy] if fmt == "reel" else list(range(7))
            pool.sort(key=lambda i: (READINESS[i["status"]], i.get("series") or "~", i["episode"] or 0,
                                     -(i["score"] or 0), int(i["id"][1:])))
            want = quotas(n, self.settings["pillars"])
            picked: dict[str, list[dict]] = {}
            for pillar, k in want.items():
                got = [i for i in pool if i["pillar"] == pillar][:k]
                picked[pillar] = got
                if len(got) < k:
                    shortfalls.append(f"{k - len(got)} more {fmt} idea(s) for {pillar}")
            # Give unfilled slots to whatever is left in the backlog.
            spare = n - sum(len(v) for v in picked.values())
            chosen_ids = {i["id"] for v in picked.values() for i in v}
            for i in [i for i in pool if i["id"] not in chosen_ids][:spare]:
                picked.setdefault(i["pillar"], []).append(i)
            order = _interleave(picked)
            if len(order) < n:
                shortfalls.append(f"{fmt}: {n - len(order)} slot(s) empty this week")
            for idx, idea in enumerate(order):
                if fmt == "reel" and free:
                    day = days[free[math.floor(idx * len(free) / max(len(order), 1)) % len(free)]]
                else:
                    day = days[(math.floor(idx * 7 / max(len(order), 1)) + offset * 3) % 7]
                made.append(self.schedule(idea["id"], day, status="proposed", auto=True))
                taken.add(idea["id"])
        self._assign_ctas([p for p in self.posts if p["date"] in week and p["status"] in ("proposed",)], week)
        return {"week": monday.isoformat(), "posts": made, "shortfalls": shortfalls}

    def series_days(self, monday: dt.date) -> dict[str, int]:
        """Series that own a weekday ("Mon", "Sat (every other week)", "Fri (every other week, odd)"), as weekday numbers."""
        names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        out = {}
        for key, s in self.data["series"].items():
            day = (s.get("day") or "").strip().lower()
            if s.get("merged_into") or day[:3] not in names:
                continue
            # "every other week" runs on even weeks; "every other week (odd)" on the weeks between,
            # so two fortnightly series can share one weekday.
            if "every other" in day and (monday.toordinal() // 7) % 2 != ("odd" in day):
                continue
            out[key] = names.index(day[:3])
        return out

    def _assign_ctas(self, proposed: list[dict], week: set[str]) -> None:
        """Calls to action on purpose: coaching on a few teaching posts, follow on series, many with none."""
        all_week = [p for p in self._live_posts() if p["date"] in week]
        coaching_left = self.settings["coaching_per_week"] - sum(
            1 for p in all_week if p["cta"] == "coaching" and p["status"] != "proposed")
        auto = []
        for p in proposed:  # his own choices first, so they count against the coaching limit
            cta = self.idea(p["idea"]).get("cta")
            if cta:
                p["cta"] = cta
                coaching_left -= cta == "coaching"
        for p in sorted(proposed, key=lambda p: (-(self.idea(p["idea"])["score"] or 0), p["date"])):
            idea = self.idea(p["idea"])
            if idea.get("cta"):
                continue
            if p["format"] == "long-form":
                p["cta"] = "follow"
            elif idea["pillar"] == "strength" and coaching_left > 0:
                p["cta"], coaching_left = "coaching", coaching_left - 1
            elif idea.get("series"):
                p["cta"] = "follow"
            else:
                p["cta"] = {"strength": "save", "run": "comment", "humour": "send", "life": "none"}.get(
                    idea["pillar"], "none")
            auto.append(p)
        need_none = math.ceil(self.settings["no_cta_share"] * len(all_week)) - sum(
            1 for p in all_week if p["cta"] == "none")
        for p in [p for p in reversed(auto) if p["cta"] in ("save", "send", "comment")][:max(need_none, 0)]:
            p["cta"] = "none"

    def approve_week(self, monday: str | dt.date) -> list[dict]:
        monday = monday_of(parse_date(monday))
        week = {(monday + dt.timedelta(days=d)).isoformat() for d in range(7)}
        done = []
        for p in self.posts:
            if p["date"] in week and p["status"] == "proposed":
                p["status"] = "planned"
                idea = self.idea(p["idea"])
                if idea["status"] == "idea":
                    idea["status"] = "planned"
                done.append(p)
        if not done:
            raise EditError(f"nothing proposed for the week of {monday}; run plan-week first")
        return done

    # ----- stories
    def plan_stories(self, monday: str | dt.date) -> dict[str, dict]:
        """Stories for each day of a week: the day's theme, plus a share and a sticker for each post that day.

        Frames he edited or added by hand (no "auto" flag) are kept when a week is planned again.
        """
        monday = monday_of(parse_date(monday))
        themes = self.settings.get("story_days") or DEFAULT_STORY_DAYS
        names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        store = self.data.setdefault("stories", {})
        out = {}
        for d in range(7):
            day = monday + dt.timedelta(days=d)
            key = day.isoformat()
            theme = themes.get(names[d], {})
            frames = []
            for p in sorted((p for p in self._live_posts() if p["date"] == key and p["format"] != "story"),
                            key=lambda p: p["id"]):
                idea = self.idea(p["idea"])
                what = "carousel" if p["format"] == "carousel" else "video" if p["format"] == "long-form" else "reel"
                frames.append({"kind": "share", "post": p["id"], "when": "within an hour of posting",
                               "text": f"New {what}: {idea['title']}",
                               "sticker": "Share the post itself" + (" (YouTube link sticker)" if what == "video" else "")})
                if p["cta"] == "coaching":
                    frames.append({"kind": "coaching", "post": p["id"], "when": "evening",
                                   "text": "Want this built into your own program?",
                                   "sticker": "Link sticker: coaching site"})
                elif idea.get("series"):
                    name = self.data["series"].get(idea["series"], {}).get("name", idea["series"])
                    frames.append({"kind": "question", "post": p["id"], "when": "evening",
                                   "text": f"{name}: what should the next episode be?",
                                   "sticker": "Question box: your ideas for the next episode"})
                elif p["format"] == "reel":
                    frames.append({"kind": "poll", "post": p["id"], "when": "a couple of hours after",
                                   "text": f"{(idea['hook'] or idea['title']).rstrip('.!?')}. Agree?",
                                   "sticker": "Poll: Agree / No way"})
            for kind, text, sticker in theme.get("frames", []):
                frames.append({"kind": kind, "post": None, "when": "during the day", "text": text, "sticker": sticker})
            for f in frames:
                f["auto"] = True
            kept = [f for f in store.get(key, {}).get("frames", []) if not f.get("auto")]
            store[key] = {"theme": theme.get("theme", ""), "frames": frames + kept}
            out[key] = store[key]
        return out

    def stories(self, start: str | dt.date, days: int = 7) -> dict[str, dict]:
        s = parse_date(start)
        keys = {(s + dt.timedelta(days=d)).isoformat() for d in range(days)}
        return {k: v for k, v in sorted(self.data.get("stories", {}).items()) if k in keys}

    def add_story(self, date: str | dt.date, text: str, *, kind: str = "behind", sticker: str = "",
                  when: str = "during the day") -> dict:
        if kind not in STORY_KINDS:
            raise EditError(f"unknown story kind {kind!r} (kinds: {', '.join(STORY_KINDS)})")
        key = parse_date(date).isoformat()
        day = self.data.setdefault("stories", {}).setdefault(key, {"theme": "", "frames": []})
        frame = {"kind": kind, "post": None, "when": when, "text": text, "sticker": sticker}
        day["frames"].append(frame)
        return frame

    # ----- views
    def rows(self, start: str | dt.date, days: int = 14) -> list[dict]:
        s = parse_date(start)
        e = s + dt.timedelta(days=days)
        out = []
        for p in sorted(self._live_posts(), key=lambda p: (p["date"], p["id"])):
            d = dt.date.fromisoformat(p["date"])
            if s <= d < e:
                i = self.idea(p["idea"])
                series = self.data["series"].get(i.get("series") or "", {}).get("name")
                out.append({"post": p["id"], "idea": i["id"], "date": p["date"], "day": d.strftime("%a"),
                            "format": p["format"], "platforms": p["platforms"], "pillar": i["pillar"],
                            "title": i["title"], "hook": i["hook"], "cta": p["cta"],
                            "post_status": p["status"], "status": i["status"], "score": i["score"],
                            "draft": i["draft"], "series": f"{series} #{i['episode']}" if series else None,
                            "location": i["location"], "hook_type": i.get("hook_type"),
                            "topic": i.get("topic"), "pace": i.get("pace"), "goal": i.get("goal"),
                            "intent": self.intent_of(i, p["cta"])[0], "intent_set": bool(i.get("intent")),
                            "bet": self.bet_line(i)})
        return out

    def shoot_list(self, monday: str | dt.date) -> dict:
        """What to film so the week's plan can be met, grouped by where it is filmed.

        Most of the week is filmed in one batch session the day before it starts (settings
        "batch"); one-offs (trends) and long-form keep their own film-by date.
        """
        monday = monday_of(parse_date(monday))
        batch = {**DEFAULT_SETTINGS["batch"], **(self.settings.get("batch") or {})}
        names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        bday = names.index(str(batch.get("day") or "sun")[:3].lower()) if batch.get("day") else None
        session = monday - dt.timedelta(days=(monday.weekday() - bday) % 7 or 7) if bday is not None else None
        groups: dict[str, list[dict]] = {}
        minutes, in_batch, total = 0, 0, 0
        for r in self.rows(monday, 7):
            if r["status"] not in ("idea", "planned"):
                continue  # already filmed
            idea = self.idea(r["idea"])
            total += 1
            film_by = dt.date.fromisoformat(r["date"]) - dt.timedelta(days=self.settings["film_days_before"])
            batched = bool(session) and not idea.get("one_off") and idea["format"] != "long-form"
            if batched:
                film_by = session
                key = f"reel-{idea.get('pace') or 'steady'}" if idea["format"] == "reel" else idea["format"]
                minutes += batch["minutes"].get(key, 20)
                in_batch += 1
            groups.setdefault(idea["location"], []).append({
                "idea": idea["id"], "title": idea["title"], "hook": idea["hook"], "format": idea["format"], "draft": idea.get("draft"),
                "post_on": r["date"], "film_by": film_by.isoformat(), "batch": batched,
                "shots": idea["shots"] or DEFAULT_SHOTS[idea["format"]]})
        for items in groups.values():
            items.sort(key=lambda x: x["film_by"])
        out = {"week": monday.isoformat(), "locations": groups, "guide": RECORDING_GUIDE}
        if session:
            from .cinematography import coverage
            shots = [s for items in groups.values() for x in items if x["batch"] for s in x["shots"]]
            out["batch"] = {"date": session.isoformat(), "pieces": in_batch, "of": total, "minutes": minutes,
                            "hours": batch["hours"], "fits": minutes <= batch["hours"] * 60,
                            "share": round(in_batch / total, 2) if total else 0.0, "target_share": batch["share"],
                            "angles": coverage(shots) if in_batch else None}
        return out

    def week_report(self, monday: str | dt.date) -> dict:
        """Planned versus posted for one week, with whatever results were recorded."""
        monday = monday_of(parse_date(monday))
        rows = [r for r in self.rows(monday, 7) if r["post_status"] != "proposed"]
        posted = [r for r in rows if r["post_status"] in ("posted", "measured")]
        missed = [r for r in rows if r["post_status"] == "planned"]
        totals: dict[str, float] = {}
        for r in posted:
            for k, v in self.post(r["post"])["results"].items():
                totals[k] = totals.get(k, 0) + v
        by_pillar = {}
        for r in rows:
            b = by_pillar.setdefault(r["pillar"], {"planned": 0, "posted": 0})
            b["planned"] += 1
            b["posted"] += r in posted
        return {"week": monday.isoformat(), "planned": len(rows), "posted": len(posted),
                "missed": [{"post": r["post"], "date": r["date"], "title": r["title"], "status": r["status"]}
                           for r in missed],
                "by_pillar": by_pillar, "totals": totals,
                "results": [{"post": r["post"], "title": r["title"], **self.post(r["post"])["results"]}
                            for r in posted]}


def _interleave(picked: dict[str, list[dict]]) -> list[dict]:
    """Order a week so the same pillar is not posted twice in a row when it can be avoided."""
    queues = {k: list(v) for k, v in picked.items() if v}
    out, last = [], None
    while queues:
        options = sorted(queues, key=lambda k: (k == last, -len(queues[k])))
        k = options[0]
        out.append(queues[k].pop(0))
        last = k
        if not queues[k]:
            del queues[k]
    return out


# ----- text and HTML

def format_intent_mix(m: dict) -> str:
    from . import intent as lenses
    if not m["posts"]:
        return f"nothing planned for the week of {m['week']}"
    lines = [f"Week of {m['week']}: {m['posts']} posts by intent"]
    for name, n in m["mix"].items():
        L = lenses.get(name)
        secs = L["edit"].get("seconds", ["?", "?"])
        lines.append(f"  {name:<12}{n:>3}  cut {secs[0]} to {secs[1]} s, ask: {L['edit'].get('cta', 'none')}, "
                     f"post from tier {L['post_from']}" if n else f"  {name:<12}{n:>3}")
    lines += [f"  {r['date'][5:]} {r['post']:<5}{r['intent']:<12}{'' if r['set'] else '(read) '}{r['title']}" for r in m["rows"]]
    return "\n".join(lines + m["notes"])

def format_rows(rows: list[dict]) -> str:
    if not rows:
        return "nothing on the calendar for these dates"
    lines, week = [], None
    for r in rows:
        w = monday_of(dt.date.fromisoformat(r["date"]))
        if w != week:
            week = w
            lines.append(f"Week of {w:%a %d %b %Y}")
        extra = " ".join(x for x in [f"[{r['series']}]" if r["series"] else "",
                                     f"score {r['score']:g}" if r["score"] is not None else "",
                                     "(proposed)" if r["post_status"] == "proposed" else ""] if x)
        lines.append(f"  {r['day']} {r['date'][5:]}  {r['post']:<5}{r['format']:<10}{r['pillar']:<9}"
                     f"{r['status']:<9}cta {r['cta']:<9}{r['title']} {extra}".rstrip())
        if r["hook"]:
            lines.append(f"{'':<23}hook: {r['hook']}")
        if r.get("bet"):
            lines.append(f"{'':<23}bet: {r['bet']}")
    return "\n".join(lines)


def format_stories(stories: dict[str, dict]) -> str:
    if not stories:
        return "No stories planned for these days; run plan-stories WEEK."
    lines = []
    for key, day in stories.items():
        d = dt.date.fromisoformat(key)
        lines.append(f"{d:%a %d %b}  {day['theme']}")
        for f in day["frames"]:
            lines.append(f"  [{f['kind']}] {f['text']}" + (f"  ({f['sticker']})" if f.get("sticker") else "")
                         + (f"  {f['when']}" if f.get("when") else ""))
    return "\n".join(lines)


def format_bets(b: dict) -> str:
    lines = []
    if not b["scored"]:
        lines.append("No measured posts with results yet. Record them with post-result ID --reach N --shares N --follows N.")
    for s in b["scored"]:
        mark = {True: "won ", False: "lost", None: "    "}[s["won"]]
        lines.append(f"  {mark} {s['date']} {s['title']}: reach {s['reach']:,.0f}, "
                     f"{s['shares_per_k']:g} shares and {s['follows_per_k']:g} follows per 1,000  ({s['bet']})")
    for dim, groups in b["by"].items():
        if groups:
            lines.append(f"By {dim.replace('_', ' ')}:")
            for k, g in groups.items():
                lines.append(f"  {k:<16}{g['posts']:>3} posts  {g['won']} won  hit rate {g['hit_rate']:.0%}  "
                             f"follows {g['follows_per_k']:g}/1,000" + ("" if g["enough"] else "  (too few to call)"))
    if b["open"]:
        lines.append(f"Open bets ({len(b['open'])}):")
        lines += [f"  {o['date']} {o['post']} {o['title']}: {o['bet']}" for o in b["open"]]
    return "\n".join(lines)


def format_shoot_list(sl: dict, scripts: bool = False) -> str:
    lines = [f"Shoot list, week of {sl['week']}"]
    b = sl.get("batch")
    if b and b["pieces"]:
        lines.append(f"Batch session {b['date']}: {b['pieces']} of {b['of']} pieces, about {b['minutes']} min "
                     f"of {b['hours'] * 60} min" + ("" if b["fits"] else " (too much for one sitting: split it or move some)"))
    if not sl["locations"]:
        lines.append("  nothing left to film for this week")
    for loc, items in sorted(sl["locations"].items()):
        lines.append(f"\n{loc} ({len(items)})")
        for it in items:
            when = "batch" if it.get("batch") else f"film by {it['film_by']}"
            lines.append(f"  {it['idea']} {when} (posts {it['post_on']}): {it['title']}")
            if it["hook"]:
                lines.append(f"      hook: {it['hook']}")
            for s in it["shots"]:
                lines.append(f"      - {s}")
            if it.get("draft"):
                lines.append(f"      script: {it['draft']}")
                if scripts and Path(it["draft"]).is_file():
                    lines += [f"        {n}. {ln.strip()}" for n, ln in
                              enumerate((x for x in Path(it["draft"]).read_text().splitlines()
                                         if x.strip() and not x.lstrip().startswith("#")), 1)]
    if b and b.get("angles") and not b["angles"]["ok"]:
        from .cinematography import angle
        a = b["angles"]
        lines.append(f"\nCamera angles: the batch covers {a['count']} of the {a['need']} it should "
                     f"({', '.join(a['angles']) or 'none named'}). Add:")
        lines += [f"  - {angle(i)['name']}: {angle(i)['how']}" for i in a["add"]]
        lines.append("  (all angles and in-camera transitions: stylebrain angles)")
    lines.append("\nRecording guide")
    lines += [f"  - {g}" for g in sl["guide"]]
    return "\n".join(lines)


def format_week_report(rep: dict) -> str:
    lines = [f"Week of {rep['week']}: {rep['posted']} of {rep['planned']} planned posts went out"]
    for k, v in rep["by_pillar"].items():
        lines.append(f"  {k:<9} {v['posted']}/{v['planned']}")
    if rep["missed"]:
        lines.append("Not posted:")
        lines += [f"  {m['date']} {m['post']} {m['title']} (still {m['status']})" for m in rep["missed"]]
    if rep["totals"]:
        lines.append("Totals: " + ", ".join(f"{k} {v:g}" for k, v in rep["totals"].items()))
        for r in rep["results"]:
            nums = ", ".join(f"{k} {v:g}" for k, v in r.items() if k not in ("post", "title"))
            lines.append(f"  {r['post']} {r['title']}: {nums or 'no numbers yet'}")
    else:
        lines.append("No results recorded yet (post-result ID --views N ...).")
    return "\n".join(lines)


def to_html(plan: Plan, start: str | dt.date, days: int = 28, title: str = "Content calendar") -> str:
    """A self-contained page of the calendar, one row per week, for review."""
    s = monday_of(parse_date(start))
    rows = plan.rows(s, days)
    by_day: dict[str, list[dict]] = {}
    for r in rows:
        by_day.setdefault(r["date"], []).append(r)
    e = html.escape
    weeks = []
    for w in range(math.ceil(days / 7)):
        cells = []
        for d in range(7):
            day = s + dt.timedelta(days=w * 7 + d)
            cards = "".join(
                f'<div class="card {e(r["pillar"])}"><div class="meta">{e(r["format"])} · {e(r["pillar"])}'
                f'{" · " + e(r["series"]) if r["series"] else ""}</div><div class="t">{e(r["title"])}</div>'
                + (f'<div class="h">“{e(r["hook"])}”</div>' if r["hook"] else "")
                + f'<div class="meta">CTA: {e(r["cta"])} · {e(r["status"])}'
                + (" · proposed" if r["post_status"] == "proposed" else "") + "</div></div>"
                for r in by_day.get(day.isoformat(), []))
            st = plan.data.get("stories", {}).get(day.isoformat())
            if st and st["frames"]:
                cards += (f'<div class="st"><div class="meta">Stories · {e(st["theme"])}</div>'
                          + "".join(f'<div>{e(f["kind"])}: {e(f["text"])}</div>' for f in st["frames"]) + "</div>")
            cells.append(f'<td><div class="d">{day:%a %d %b}</div>{cards}</td>')
        weeks.append(f'<tr>{"".join(cells)}</tr>')
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{e(title)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{{font:14px/1.4 system-ui,sans-serif;margin:24px;color:#1d1d1f;background:#fafafa}}
table{{border-collapse:collapse;width:100%;table-layout:fixed}}td{{vertical-align:top;border:1px solid #ddd;padding:6px;background:#fff}}
.d{{font-weight:600;font-size:12px;color:#666;margin-bottom:4px}}.card{{border-left:4px solid #999;padding:4px 6px;margin:4px 0;background:#f4f4f4;border-radius:4px}}
.strength{{border-color:#c0392b}}.run{{border-color:#2471a3}}.humour{{border-color:#d4ac0d}}.life{{border-color:#1e8449}}
.st{{font-size:11px;border-top:1px dashed #ccc;margin-top:6px;padding-top:4px;color:#444}}
.t{{font-weight:600}}.h{{font-style:italic}}.meta{{font-size:11px;color:#666}}
</style></head><body><h1>{e(title)}</h1><p>From {s:%d %b %Y}, {len(rows)} posts. Nothing posts automatically.</p>
<table>{"".join(weeks)}</table></body></html>"""
