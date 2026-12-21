# Hotdog Fighting

A Flask news feed for MMA and boxing. Every article appears individually, newest publication date first. Tap a UFC event tag to see all tagged articles for that card in the same order. The event page includes a separate link to the official UFC card. On mobile, use the topic selector to switch between MMA and boxing.

## Run locally

Use Python 3.11 or newer:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py
```

Open http://localhost:8000. On macOS/Linux use `.venv/bin/python`.

The single-process launcher uses Waitress, refreshes RSS feeds every 90 minutes, and refreshes UFC cards every six hours. Both jobs start in the background so pages can load immediately. Each category displays its latest 50 articles with publisher, publication time in UTC, and any relevant event tags. Tags never change article ordering. Analytics tracks article clicks and supports browser exclusion via `?analytics=off`; `?analytics=on` reverses it.

## Configuration

To run the private Regional Interview Desk locally and keep its records across restarts, run

```powershell
.venv\Scripts\python.exe interview_preview.py --local-desk --port 8023
```

Open [the local Interview Desk](http://127.0.0.1:8023/interview-desk). The local passcode is `frank-preview`. The launcher binds to loopback. The ignored `.interview-desk.sqlite3` file beside the launcher holds fighter briefs, private invitations, transcripts, drafts and the signing key. The Regional calendar, card settings, editorial stories and discussions use the neighboring `news.db`. Back up both files together when the local desk is stopped. Launch it again on the same port to keep using previously copied local links.

Choose an MMA or boxing card from **Event**, then click **Open card**. Use **Edit event details** to update its listing or calendar visibility, **Edit bout lineup** to correct the matchups, and **Manage briefs** to copy the roster for Dot and import its research. The fighter roster handles invitations and interview drafts. **Article desk** handles other coverage, including previews, publication and withdrawal. The card’s comments link opens its moderation queue. **Interview limits & feeds** sets the card’s interview allowance, pauses new calls and shows calendar import results.

**Regional records** opens a filterable directory for events, promoter outreach, and published coverage. For a separate full-access desk login, set `INTERVIEW_DESK_STAFF` to a JSON object mapping lowercase usernames to Werkzeug scrypt password hashes. Generate the value for a user by running the following and entering their independent desk password at the prompt.

```powershell
.venv\Scripts\python.exe -c "from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass('Desk password: '), method='scrypt'))"
```

Use the hosting environment to store the JSON mapping. To revoke a user or rotate their password, update the mapping and restart the desk. The old session cannot authenticate against the updated mapping.

Each confirmed fighter's row has **Create fighter invite** and **Invite a coach**. For a coach, enter the guest's name and choose **Create coach invite**, then **Copy coach invite**. The link identifies the coach, fighter, opponent and card. Hotdog uses the selected fighter's matching brief at the start of the call, or the confirmed matchup if a brief is still pending. Each active coach invite uses one of the card's interview spots. The coach's transcript and article stay separate from the fighter's. Use the live desk for links you send to guests.

Publishing in this workspace updates the local Regional pages. Local invite and publication links open on this computer. The older memory preview keeps its own session data.

For an interview outside a fight card, open **Standalone interviews**. Enter the guest’s name, an optional role, the topic, and a duration of 1–120 whole minutes. Five minutes is the default. Select the Regional MMA or Boxing feed, create the invite, and copy the private link beside the guest’s name. The guest sees the time limit before accepting. Published stories have their own shareable pages.

The desk saves each connected call’s time limit and retries overdue hangups after a restart. If a microphone disconnects, the guest can reconnect it during the same call and repeat anything missed.

As the guest speaks, the interview tab keeps a copy of incoming transcript fragments and periodically saves the conversation privately to the desk. After a dropped call, the guest can reopen the original invite in the same browser, review the captured answers, and choose whether to submit them. A normal finish can retry delivery, and repeated submissions produce one draft. Words the voice service has not yet transcribed can be lost in an abrupt disconnect.

Every Regional card has a **Create promoter invite** button in the private desk. Enter a promoter’s name, choose 5, 6, 7, or 10 minutes (default 6), then copy the link beside their name. Repeat for each promoter. Each person has their own private link, call allowance, transcript and preview. Creating another invitation for the same name on the same card keeps their existing interview or renews their expired invitation. The card’s fighter and coach allowance is separate. Voice usage starts when each promoter connects. When they accept, Hotdog prepares a compact briefing from the current lineup and the available research for both corners. Cards awaiting a lineup can still host a promoter interview. After a consenting live interview, the writer uses the transcript and the current public card to produce a **Promoter Preview** on the same publication schedule as fighter and coach features.

For a two-minute sample conversation about a card, use **Create demo invite** in the card’s Interview Desk. A single-use link saves completion status. Select **Reusable demo with card research and conversation memory** to let the guest return to the same link, discuss the current lineup and fighter research, and pick up from recent conversation. Reusable demos ask permission to save the conversation before each call. Keep the reusable link private. The owner can select **Expire link** when the demo is idle. Demos never create articles.

The demo list shows when the invitation page was first and last opened in a guest browser. Owner previews and plain link requests do not count. Open times reflect visits to the private link, without verifying who used it.

On the live Interview Desk, fighters who agree to automatic publication have their transcript submitted when the call ends. The app stores the transcript privately in PostgreSQL and queues an AI-written feature for publication ten minutes after submission. The existing app scheduler checks the durable queue every 15 seconds. A transcript that cannot produce a usable, sourced feature stays in **Review draft**. Saving edits stops automatic publication for that draft. Published interviews can be edited or taken down from **Edit article**. Set `INTERVIEW_AUTO_PUBLISH=0` to pause automatic writing and publishing or set `INTERVIEW_ARTICLE_MODEL` to choose a writing model. Without an override, the writer uses the configured text model.

If the writer credential is missing, interviews wait in the queue until the service restarts with a working credential. After three failed writing attempts, the desk owner can open the draft and choose **Retry AI writing**. Retrying keeps the original publication time. An overdue feature can post on a subsequent scheduler check after writing and publication checks succeed.

The automatic publisher checks the transcript and copy for contact details and rechecks the event and the matchups covered by the feature before posting. Drafts that need an editor stay private. If a fighter’s bout leaves the card, open **Articles from previous matchups** in the live Interview Desk to review the transcript, correct the article, or take it down. Its existing edit link still works.

- `DB_FILE`: SQLite path; defaults to `news.db` beside `app.py`. Use an absolute path on persistent production storage.
- `PORT`: HTTP port, default 8000.
- `REFRESH_MINUTES`: RSS interval, default 90 minutes.
- `OPENAI_API_KEY`: optional, enables AI event tagging.
- `OPENAI_GROUPING_MODEL`: tagging model, default `gpt-4.1-mini` (historical variable name retained).

Set values in your shell or hosting environment. For local API configuration, the ignored `.env.ai` supports simple `OPENAI_API_KEY=...` and `OPENAI_GROUPING_MODEL=...` lines. Environment values take priority. The legacy `.env` is never loaded. Do not reuse its historically exposed key; revoke/rotate it with the provider if still valid. Removing a tracked secret does not revoke it or erase Git history.

The Procfile launches `python app.py`. Use one application process with persistent SQLite storage. `create_app()` initializes storage but does not start background jobs when imported by another WSGI launcher. In that mode schedule the refresh commands externally. Logs go to standard output/error.

## Refresh and checks

```powershell
python app.py --init-db
python app.py --refresh
python app.py --refresh-events
python app.py --refresh-amateur
python app.py --match-events
python app.py --events-status
python -m unittest discover -s tests -v
node --test tests/*.test.cjs
```

RSS ingestion has transient retries, download time/size limits, per-entry validation, and up to four concurrent feeds. Failures retain previous articles. Links are unique and dates are normalized to UTC.

## Event tags

The official `https://www.ufc.com/events` listing supplies up to 12 cached cards from the past 14 days through the next 120 days. Cached data includes start times, bout pairings, athlete profile IDs and names. The reader uses `truststore` with certificate and hostname checks enabled. Card changes retain history in `ufc_card_history`. Failed requests/parses preserve last-good snapshots and record staleness. `GET /api/events` exposes public cached data without triggering a fetch.

Explicit references to verified numbered events can display badges immediately. AI reviews up to 40 changed candidate articles per run using public headline/date and cached card evidence. Roster mentions use a 60-day pre-event window; explicit numbered-event references can match farther ahead. Coverage through seven days after an event remains eligible. Archived full-fight videos and ambiguous identities are excluded from roster matching. A tag such as “Fighter on UFC 336” identifies coverage of an athlete on an upcoming card. The six-hour main-card grace window avoids treating an in-progress event as past.

Decisions are cached per article in `event_story_links`, validated against known events and confidence >= 0.85, and invalidated when article/card inputs change. OpenAI requests use structured output, `store=false`, and no automatic retries. Usage is billed to the configured OpenAI project. Without a key or when the API fails, articles remain visible and explicit numbered-event badges still work. Page loads never call AI. Automatic story grouping and group naming are disabled; historical assignments/titles remain in SQLite but do not affect display or tagging.

## California amateur calendar

The Regional page (`/regional`) covers 16 states and shows a rolling four-month window. Later dates already published by a source are available under **Events beyond this window**. `regional_sources.py` records the authorities, promoters and review method for each state. `regional_pilot_cards.py` and `regional_pilot_lineups.py` hold dated checks of sources that the desk reviews manually. Keep the event slug when a date, venue or matchup changes and update the dated source evidence with the card.

The launcher refreshes CAMO, Nevada’s commission calendars and the pilot states’ USA Boxing listings at startup and every six hours. Independently cached feeds retain the last successful listings after a failed refresh. The local desk’s **Refresh Regional calendars** button runs the same calendar imports. Recent past listings that drop out of a source calendar are retained for 45 days.

Each card has a page under `/regional/events/` keyed by its source identifier, with a link to the official card and a share button. The SQLite event page index retains these pages across calendar refreshes, including after cards leave the Regional calendar. Existing `/amateur` URLs still work. To add editorial coverage, add a story under the event slug in `ARTICLES_BY_EVENT` in `amateur_coverage.py` and set `published_on` to its California publication date in YYYY-MM-DD format. Interview Desk articles record their publication time when the editor publishes them. Run `python app.py --refresh-amateur` to refresh the calendars directly.

The calendar refresh also imports public CAMO bout lineups. Each event keeps its last successful lineup if its page is temporarily unreachable. USA Boxing’s public calendar supplies event details. The event page links to available commission, promoter and Tapology evidence and shows when the lineup is pending. Use **Manage briefs** to prepare the current roster for Dot. Pairings flagged for source review stay out of the copied request until the desk clears the hold.

**Hotdog’s Friday Fight Sheet** opens at `/regional/friday`. Sharing a dated edition keeps that weekend’s URL. The first issue covers December 11–13, 2026. Starting the following week, the calendar refresh builds the current California weekend edition from both official calendars. When the listings change, the configured text model can select a lead from verified listing details. Reading the guide makes no model calls. Later editions are saved in the configured Regional PostgreSQL database or the local SQLite database.

**Both Corners** appears on an event page once a fighter on the listed matchup has a published interview with a quote that matches their transcript. The desk offers a **Promoter share kit** for each published fighter or promoter interview. Open it to copy the caption and article link or download the graphic.

**Who ya got?** appears beside confirmed Regional bouts. Fans can pick a fighter, see the split, change their pick and share a direct matchup link. Each browser gets one pick per matchup. Voting closes at the recorded card start, or at midnight Pacific at the beginning of the event date when the start time is unknown. The Friday Fight Sheet features one confirmed matchup when its cards have a lineup. Regional picks use the same database configuration as comments.

Every Regional event, article and published interview has a separate discussion at its URL followed by `#discussion`. Readers post with a display name and their comments appear immediately. The owner can remove published comments in the Interview Desk at `/interview-desk/comments`. Any comments submitted under the earlier review policy stay private until reviewed. Comments are stored in the PostgreSQL database configured by `INTERVIEW_DATABASE_URL`, or in `DB_FILE` locally without PostgreSQL. The public site and the desk must use the same database.

### Nationwide Regional rollout

`render.yaml` schedules daily discovery at 14:00 UTC and runs a continuous editorial worker. Both use the existing `INTERVIEW_DATABASE_URL`. Discovery looks 90 days ahead across USA Boxing, Combat Registry, CAMO, commissions and promoter calendars. The worker prioritizes cards 7–40 days away. It checks lineups daily beyond 30 days, every 12 hours within 30 days, every four hours within a week and every two hours on event days. For the first three days after the event it checks for results every four hours. The worker retries temporary calendar failures after 15 minutes, an hour and four hours, and retains the latest successful listings. See `/interview-desk/nationwide` for the latest scan and outstanding retries.

1. Create the two services from `render.yaml`. In the Hotdog Fighting Render workspace, the Blueprint references the production web service's existing PostgreSQL URL and Python version for both services, and its OpenAI key for the worker. Turn on `NATIONWIDE_ENABLED=1` on the web service. Enable the existing signed fighter-brief upload page if Dot will use it.
2. Run the cron once from Render and check the coverage dashboard. The worker looks for published bouts throughout the 90-day discovery window and displays verified lineups on their event pages. Card preview work opens 40 days before fight night. Check a state page, a new event page, and a card marked `ready` on the dashboard before switching the worker to `NATIONWIDE_AUTO_PUBLISH=1` in `render.yaml`. With the switch on, previews go live once a named matchup is confirmed and a matching brief arrives or the assigned publish deadline passes. Profiles, labeled opinions and fight-week breakdowns use separate slots when supported by public evidence. Recaps appear when Combat Registry posts an explicit bout result. The existing consented interview publishing flow stays in the same Regional feed.
3. The worker reserves a maximum of $290 per UTC month for its own OpenAI requests by default. `NATIONWIDE_API_BUDGET_USD` accepts a lower whole-dollar amount. The estimated budget covers both GPT-6 Luna extraction and GPT-6.2 Sol editorial selection and bounded search. Calendar scanning and template-based coverage from verified data can continue when reservations stop. This setting governs this worker's API calls. Apply the separate $300 project limit under **Limits**, with **Enforce a hard limit** enabled. [OpenAI project settings](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform)

With auto-publishing enabled, the same worker checks for one event guide from 60 days out through the day before the event, using Pacific calendar dates. On startup it brings eligible waiting cards forward. It looks for a confirmed pairing before publishing, skips existing coverage and merged listings, and checks the queue again at publication. A guide leaves the card open for a later lineup preview. Cancellations, venue changes and rescheduling hide an outdated guide.

The first backfill uses dated reporting and exclusions in `guide_backfill.json`. The worker matches that reporting against current listings. A documented check of the public card and official source less than an hour old can be applied on startup while holding a lock on the event. Older checks require a fresh source read. For other cards it checks public event details and optional background from the same site, verifies supporting excerpts and runs a second editorial check under the existing budget. It checks for changed material daily and retries temporary model failures. Each article retains its source URLs and appears under `/regional/events/<event>/stories/event-guide`.

Open **Brief assignments** in the Interview Desk for upcoming outreach opportunities, contributor activity and Dot setup. Each researcher schedules the task in their own account. The worker rechecks waiting cards after a submission. Private notes stay in the Desk. Previews and profiles can use independently verified public facts from cited sources.

Manual imports use the existing browser-only `/fighter-briefs` portal with its scoped passcode. After signing in, use **Cards awaiting research**, confirm the exact fighter and opponent, and submit the public background, sources and interview leads. The worker independently checks public excerpts it publishes. For outreach, open **Promoter outreach**, claim one notice, send the displayed subject and body from the authorized mailbox, and click **Record sent** after the send succeeds. The portal queues notices only where a public organizer email is available from supported event markup. If a send is uncertain, look for it in Sent before taking further action. Claimed notices stay out of future runs. A Dot routine and its authorized mailbox must be set up separately in Dot.

### Fighter Briefs API

Generate a different random key for each contributor in your own terminal.

```sh
python -c "from secrets import token_urlsafe; from hashlib import sha256; key = token_urlsafe(32); print(key); print(sha256(key.encode()).hexdigest())"
```

Keep the first line in the authorized client's secret storage and add the second line to the server's `HOTDOG_BRIEFS_API_KEY_HASHES` environment variable under that client's name, such as `{"aiden-dot":"<SHA-256 hash from the second line>"}`. The API starts disabled when the mapping is empty. Remove a client's entry and restart the service to revoke its key.

Send the raw key in the `Authorization: Bearer <key>` request header.

- `POST /api/fighter-briefs/claim` with JSON `{"limit":10}` reserves missing briefs on one confirmed card for two hours. The response contains `assignment` with the event, exact fighter/opponent pairs, priority, claim ID and expiry, or null when no work is available. Repeat the request to resume unfinished work. Optional filters are `state`, `sport`, `event`, and `days`. Claims skip cards that have started and prioritize days 7–40, then days 1–6, then later cards through day 90 by default. Set `limit` from 1 to 20.
- Include the returned `claim_id` with `event` and `briefs` in the submission below. If a fighter cannot be verified, submit the others first, then `POST /api/fighter-briefs/release` with `{"claim_id":"<id>","defer_hours":24}` to defer the outstanding entries. Use 0 for immediate release or up to 168 hours to defer. Existing clients may submit unclaimed briefs.

- `GET /api/fighter-briefs/queue?state=ca&days=30` returns grouped, confirmed upcoming matchups that lack a brief. Optional filters include `state`, `sport` (`mma` or `boxing`), `event` (slug), and `days` (1–365, default 30 or 365 for an exact event).
- `POST /api/fighter-briefs` accepts `application/json` with an `event` slug and a `briefs` array in the same format as the portal. Send up to 40 briefs for one card. The response lists `saved`, `already_on_file`, `roster_mismatches`, and `conflicts` by fighter. Resubmitting a brief for the same matchup preserves the saved copy. Recheck the queue before retrying a fighter listed under `conflicts`.

For an isolated local smoke test, use `python nationwide.py scan --sqlite regional-test.db` followed by `python nationwide.py work-once --sqlite regional-test.db`. Leave auto-publication disabled for the smoke test.

When browser tab storage is available, an unfinished comment survives a refresh or a trip to older comments in that thread. If a post loses its confirmation, the reader can retry it from the same tab. The desk keeps the moderator’s place as new comments arrive or other moderators review them.

## Regional audience analytics

Public Regional calendars, event pages, editorial articles and published interviews use the site's existing Google Analytics 4 property. To see recent activity after deployment, open **Reports → Realtime** and look for event names beginning with `regional_`. For a date range, use **Explore → Free form**, add **Event name** and **Page path** as rows and **Event count** and **Total users** as values, then filter **Event name** to “begins with” `regional_`. [Google's guide to Realtime](https://support.google.com/analytics/answer/9333790?hl=en)

| Reader activity | GA4 events | How to interpret it |
| --- | --- | --- |
| Browse calendars and cards | `regional_view`, `regional_sport_switch` | A Regional view includes a page load or an actual in-place change of sport. Use this event alone to count Regional views. |
| Discover coverage | `regional_open_event`, `regional_open_article`, `regional_open_interview` | Compare clicks from the calendar and event pages. A shared link opened directly registers a view on the destination. |
| Navigate the card | `regional_official_card`, `regional_jump_section`, `regional_site_navigation`, `regional_lineup_scroll` | See which controls people use and how far they scroll in a long bout lineup. |
| Read or copy a story | `regional_read_depth`, `regional_share` | The 50% and 90% milestones mark how much of the story reached the viewport. Copy outcomes distinguish a successful clipboard write from displaying a link for manual copying. |
| Use the community board | `regional_board_view`, `regional_comment_start`, `regional_comment_submit`, `regional_comment_result`, `regional_comment_page` | Compare people who see the board, begin a comment, submit it and receive a confirmed `posted` result. Duplicate and failed submissions have separate outcomes. |

For a sport-by-sport report, register `regional_sport` as an **event-scoped custom dimension** under **Admin → Custom definitions**. Useful additional dimensions are `regional_page`, `regional_section`, `share_result` and `comment_result`. Use the built-in page path or the public `event_slug` to compare cards. For example, filter to `regional_share` and break it down by page path and `share_result` to see which cards fans copied. GA4 can take 24–48 hours to make new custom dimensions available in reports. [Google's guide to custom dimensions](https://support.google.com/analytics/answer/14240153?hl=en)

To find which card or story attracted a click from a listing, use `target_event_slug` or `target_story_slug`. Published interview paths in the reports use a short ID. Opening that path takes you to the published interview. The Regional tag uses the referring site's origin and omits query strings and fragments from its page location.

Regional interaction events use public content identifiers and predefined actions and outcomes. Comment text, display names, private interview links, transcripts and drafts stay out of those events. The Interview Desk and its local preview exclude analytics. The existing `?analytics=off` preference also applies across Regional, and visits from browsers that block analytics will be absent from the reports.

## Database maintenance

The first initialization of a legacy database writes a timestamped `news.db.pre-migration-*.bak`, then deduplicates in one transaction, keeping the most recently scraped row per trimmed link (highest ID breaks ties) and enforcing unique links. Empty links are omitted. Naive legacy dates are interpreted as UTC; invalid publication dates fall back to scraped time. Invalid legacy scraped dates use the Unix epoch. The unused legacy headline column remains in the backup.

Stop old application processes before migration/restoration. To restore, copy a backup over the database; the next launch migrates again. Keep regular off-disk backups. Databases, migration backups, API keys, logs, virtual environments and IDE files are ignored by Git. Historical grouping tables are preserved to avoid deleting stored data.

## The Monday Finish

The nationwide editorial worker publishes one regional MMA article on its first poll after 9 a.m. Pacific on Monday when it has qualifying results. The issue covers the preceding Monday through Sunday. The weekly feature uses the existing `NATIONWIDE_AUTO_PUBLISH=1` switch and shared database. There is no additional service, API key or model call.

The worker reuses Combat Registry result pages fetched for recaps and reads completed CAMO amateur cards. It also checks the Texas, Pennsylvania and Louisiana commission indexes, Fight Club OC reports from SOCA Fights and official US Legacy Fighting Alliance results. These checks run at the start of each Pacific day and again after 12 hours, with hourly retries for failed downloads. Source links, check times and retry status stay internal. The public article shows state totals, event links, MMA bout lineups and available pre-fight records. The scoring breakdown stays internal.

Commission readers use PDF text and form fields when available. For image-only Louisiana MMA reports, the worker renders each page at two resolutions and runs Tesseract locally in a time- and memory-limited process. It reads the marked winner circles separately, checks the date, city and event against the commission index and requires both readings to agree. It skips unsupported layouts, ambiguous marks and incomplete sheets. The OCR dependencies and English model install with `requirements.txt`.

A state needs at least three verified regional MMA fights. A card of decisions qualifies. An incomplete card can qualify provisionally when its official listing establishes the number of bouts and at least half of its MMA bouts have verified results, with a minimum of three on that card. A card with seven MMA bouts needs four verified outcomes. Unresolved fights earn no credit. The worker rechecks open cards and replaces provisional results as more outcomes arrive. A recap alone cannot establish how many bouts were scheduled.

The worker still collects boxing results privately. On mixed cards only the MMA bouts count toward the article, weekly awards and state points. A boxing-only correction leaves the public article timestamp unchanged. The worker excludes major promotions, bare-knuckle bouts, no contests and unsupported sports. It groups duplicate listings by source, event alias, title, date and fighter pairs. Commission rulings take priority over promoter and registry reports. Each fight stays eligible for corrections until the next Monday cutoff. If every qualifying result is withdrawn, the previous issue returns to the Spotlight until corrected results arrive.

The state and promoter scores give up to 35 points for matchmaking, 25 for strength of field, 25 for competitiveness, 10 for the largest qualifying upset and 5 for activity. There is no finish bonus. The top ten states earn 10 to 1 season points each week. Only the state race resets each calendar year, dated by the Sunday that ends the week. The Dec 7–13, 2026 edition uses the same scorer with manually checked results and pre-fight records in `monday_2026_12_13.json`.

Fighter and promoter histories carry across years. The public boards, archived URLs and article links are disabled by default. Setting `REGIONAL_RANKINGS_PUBLIC=1` on the web service exposes both sports at `/regional/rankings`. The worker keeps tracking both sports while the boards are hidden. Even small shows below the state minimum contribute. A fighter qualifies after three dated fights in the same sport and confirmed pro or amateur level, including verified earlier results. Rankings use the latest known division. Ambiguous weights stay provisional. A promoter qualifies after three covered cards. The table shows their average score and how many participants who fought there before their third verified result later earned a rank.

The worker uses the opening ratings for all fights on a given day. Verified earlier wins, losses and draws set a starting rating around 1,500. A dated fight already in a starting record counts only once. After each day the result updates the base Elo at K=32. The national rating adds 40% of the gap between the average opponent rating and 1,500. Each distinct opponent counts once. Each estimate excludes the meetings between that pair and follows other opponents for two additional steps, multiplying each step’s influence by 0.4. A new result can move an inactive fighter. Confidence reflects available results, distinct opponents and links between event states. No rating bonus is awarded for travel. State comparisons use the last reported venue and require at least three fighters in the selected division.

The current worker gathers dated CAMO observations and checks verified profile links outside web requests. It prioritizes open result sheets and reads one linked profile per poll, leaving at least 15 seconds between attempts. It retries failed open-week checks after six hours. The `nationwide_rating_profiles` queue revisits linked profiles every 28 days and checks one layer of directly linked opponents. It accepts only dated results for the same sport and level from supported Combat Registry, CAMO or previously verified Tapology profile URLs. A failed refresh retains earlier evidence. A new public entry still needs a covered event. The first edition uses the reviewed, dated public evidence in `history_2026_12_13.json`. Its 1,649 earlier individual results include 13 pairings represented on both fighters’ records. No verified history is inferred from an empty page.

The shared `nationwide_rating_weeks` table saves changed ratings, including anyone affected by an opponent’s later performance. Corrections replace the open week’s changes and article together, using only earlier Sundays as the baseline. The same visibility switch controls dated ranking pages at `/regional/rankings/YYYY-MM-DD`.

The latest edition is linked above the owner's selections in [National Spotlight](/regional#national-spotlight). The stable route `/regional/monday-finish` redirects to the current article. Permalinks end in the Sunday date, for example `/regional/monday-finish/2026-12-13`. The [season archive](/regional/monday-finish/archive) links each week to its article and shows cumulative points by year. Published editions are stored in `nationwide_weekly`. The web app reads them without fetching outside results.
