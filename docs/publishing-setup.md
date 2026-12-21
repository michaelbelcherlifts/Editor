# Connecting the one-button poster

`stylebrain publish` and the "Post a video" button post a finished reel to
Instagram, TikTok, YouTube Shorts and Facebook Reels through each app's official
API, from the Mac. Every app is free to use this way, but each one needs a
one-time "developer app" that belongs to Michael. Sign-ins land in
`library/accounts/`, which is never committed and never printed.

Checked 21 Dec 2026. These consoles change their menus often, so names may
differ a little. Claude can do every step below in the browser pane once
Michael is signed in, except accepting terms, copying a secret and the final
"Allow" on each sign-in page.

## What Michael does, in order

1. Sign in, in the browser pane: Google (the account that owns the YouTube
   channel), Facebook (the account that runs the Page linked to Instagram),
   TikTok for Developers.
2. Accept each console's developer terms when they come up.
3. Double-click `Connect accounts.command` on the Desktop. For each app it
   opens a sign-in page in his browser, where he presses Allow. It asks for
   two secrets (Meta app secret, TikTok client secret): he copies each from
   the page Claude leaves open and pastes it (it stays hidden). Google's file
   is picked up from Downloads by itself.
4. From then on: double-click `Post a video.command`, pick the video, write the
   caption, press Check, read each app's version, press Post.

## YouTube Shorts

1. console.cloud.google.com: create a project, for example "Michael poster".
2. APIs & Services, Library: turn on **YouTube Data API v3**.
3. Google Auth Platform: Branding (app name, his email), Audience **External**,
   Data access: add the scope `.../auth/youtube.upload`.
4. Audience: **Publish app** so the status says **In production**. While it
   says "Testing", Google signs him out every 7 days. It stays unverified,
   which is fine for his own channel: he clicks "Advanced, go to app" once
   when he signs in.
5. Clients: create an OAuth client of type **Desktop app** and download its
   JSON (lands in Downloads as `client_secret_....json`).
6. `uv run stylebrain connect youtube`: finds that file, opens Google's sign-in,
   then moves the file into `library/accounts/`.

Videos post as public. Google's docs (Dec 2026) say uploads from unverified
API projects are no longer locked private; older pages say they are. The
poster reads back what YouTube set and says "went up private" if it locked one.
Vertical and 3 minutes or less makes it a Short. 100 uploads a day.

## Instagram and Facebook Reels (one sign-in for both)

Needs an Instagram **professional** account (creator or business) linked to a
**Facebook Page** (Instagram app: Settings, Account type and tools; then
Accounts Center, link the Page). Facebook Reels post to that Page.

1. developers.facebook.com: My Apps, Create app. Use case **Manage everything
   on your Page** plus **Manage messaging & content on Instagram** (older
   menus: type **Business**, then add **Instagram API with Facebook Login**
   and **Facebook Login for Business**).
2. App settings, Basic: note the App ID (kept in `library/accounts/apps.json`
   as `meta_app_id`) and leave the page open for the App Secret.
3. Leave the app in **development mode**: Michael is its admin, so it can post
   to his own accounts, and `http://localhost` sign-in returns are allowed
   without listing them.
4. `uv run stylebrain connect instagram`: asks for the App Secret, opens
   Facebook's sign-in asking for `instagram_basic`, `instagram_content_publish`,
   `pages_show_list`, `pages_read_engagement`, `pages_manage_posts` and
   `business_management`; he ticks his Page and Instagram account and allows.
   The token is swapped for a Page token that does not expire.
   If Facebook insists on a Login for Business configuration, make one with
   those permissions and pass `--config-id` (or save `meta_config_id`).
   Fallback: a user token from Graph API Explorer with `--token`.

About 100 API posts a day. Facebook's API takes reels of 3 to 90 seconds
only; a longer reel is skipped there and still posts everywhere else.

## TikTok

1. developers.tiktok.com: Manage apps, Connect an app (individual developer).
2. Add **Login Kit** (platform Desktop, redirect URI
   `http://localhost:8766/callback/`) and **Content Posting API** with
   **Direct Post** on. Scopes: `user.info.basic`, `video.publish`.
3. Use the **Sandbox** tab and add his TikTok account as a target user, or
   submit the app for review.
4. `uv run stylebrain connect tiktok`: the client key comes from
   `library/accounts/apps.json` (`tiktok_client_key`), the secret is asked for.

Until TikTok audits the app, every post goes up **private** ("only me"): one
tap in the TikTok app makes it public. TikTok may turn the audit down for a
personal tool. Once it passes, run `connect tiktok --audited`.

## Posting

```
uv run stylebrain publish-shortcut ~/Desktop     # "Post a video" and "Post today's reel" buttons
uv run stylebrain connect status                 # which apps are connected
uv run stylebrain post-video FILE --caption "..."          # check only, sends nothing
uv run stylebrain post-video FILE --caption "..." --post   # send it, when he asks
uv run stylebrain publish POST --dry-run         # a calendar reel: check everything, send nothing
uv run stylebrain publish today                  # today's approved calendar reel
```

One caption becomes each app's version: the hashtags on its last line are cut
to what the app allows (Instagram 5), and YouTube's title is the first line
unless he gives one. A platform with a problem (an unfilled `[weight]`, a
caption over the limit, a video too long or the wrong shape) is skipped and the
others still post. A platform that already has the video is never posted twice.
Uploads stream from disk, so a 4K export never sits whole in memory.
