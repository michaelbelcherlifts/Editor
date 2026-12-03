---
name: trend-scout
description: Use when it is time for a trend-scouting session on the burner Instagram account, or Michael asks what is trending, such as "scroll Instagram for trends", "what's trending in my niche", "check the burner", "find trending audio" or "write a trend report".
---

# Trend scouting on the burner account

Read `docs/trend-scout.md` first. It holds the hard rules, the per-session
limits, the warm-up list and the report format.

1. Load the built-in browser tools (`Claude_Browser__*`) and open
   https://www.instagram.com/ in a new tab. Check the profile icon is the burner,
   never @michaelxbelcher. Signed out, a captcha, a code request or a warning:
   stop and tell Michael. Never type a password or code.
2. Count today's sessions and actions from today's reports in
   `/mnt/project-files/trend-reports/` and stay under the limits.
3. Run the reels scout (`data/trend-scout/reels_scout.js`, see "The reels scout"
   in the doc) for the Reels-tab pass, then browse the rest at human pace: one
   action, a pause, watch noted reels to the end. Read reel pages with
   `get_page_text`; no API calls from page JavaScript.
   Never post, comment, DM, share or change the account.
   Every session also does the editing-tricks pass (doc, "A session" step 6):
   cinematic transitions and cinematography for the effects thread.
4. Write `YYYY-MM-DD-sN.md` and `YYYY-MM-DD-sN-ideas.json` in
   `/mnt/project-files/trend-reports/` (never in the repo). At least five ideas.
5. The ideas JSON is shaped for `uv run stylebrain idea-import FILE --source trend`
   (each item needs `title` and `pillar`). Tell the calendar thread only about
   time-limited ideas; growth research rounds pick up the rest.
