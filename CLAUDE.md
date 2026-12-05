# FitPitt: notes for Claude

FitPitt is a phone workout log (a home-screen web app) at https://gpitt-del.github.io/fitpitt/, served by GitHub Pages from this repo's `gh-pages` branch. There is no build step. This repo is public, so nothing secret goes in it: no API keys, no personal data.

## How the app is put together
- `index.html` loads plain scripts in this order: a b c d **n r** e f g h i j k l m **o p q s t**. a–e are the base app. The rest are add-ons that run only on this site (`STANDALONE`) and wrap or add to what the base defines (`ACT` handlers, `viewChooser`, `scanSheet`, `aim`, and so on). New features go in a new add-on file, not in edits to existing files.
- **`n.js` and `r.js` must load before `e.js`**, because `e.js` loads the log at its end and drops a program key it does not know (`r.js` registers the ready-made plans written in the coach's format). Every other add-on loads after `e.js`, so the first screen has already been drawn once when they arrive.
- Each person's log lives on their own phone (localStorage key `traininglog.v1`); a signed-in phone also syncs it to the person's account (p.js, server/).
- `sw.js` gives offline use. Bump `CACHE` on every release (`fitpitt-v32` now) **and the version in the `#brand` bar in index.html** (a check in tools/test_personal_plans.py keeps them equal); keep `SHELL` listing every app file. `tools/` is not part of the app and is not cached.
- Photo reader for InBody sheets: `m.js` plus the `ocr7/` folder (Tesseract.js 7.0.0, unmodified). Never change `ocr7/` in place; a newer reader goes in a new folder.
- Personal plans: `n.js` is the model (checking, codes, turning a plan into the program key `"mine"`); `o.js` has the screens (intake, paste a code, preview, Settings card, backups that carry the plan). The intake is five blocks for adults and five sport-focused blocks for kids (`ADULT` and `KID` in o.js); p.js picks the set by the account's role and supplies the name. The plan format is checked the same way by `tools/plancode.py`; if the format changes, change both.

## Testing and releasing
- `python3 tools/test_personal_plans.py [screenshot folder]` runs 171 end-to-end checks in simulated phones (Playwright, headless Chromium). It runs with the API address index.html ships, so a signed-out phone saves intake answers instead of texting them; `tools/test_accounts.py` covers the signed-in paths against a local Worker and a stand-in Claude.
- `python3 tools/test_update.py <previous release ref>` installs that release in a simulated phone, switches to this tree, and checks one reload brings the update, keeps the log, and works offline.
- A push to `gh-pages` is a release; Pages rebuilds in about 30 seconds. After pushing, compare the pushed files with the tested ones and check the Pages run finished.
- Push work in progress to a branch early. A whole build of personal plans was once lost because it lived only in a session that ended.
- The test tools name `encoding='utf-8'` on every file they read or write (Dec 5 2026). Windows Python reads text as cp1252 otherwise, which garbled the sample plan's symbols in the suites' screenshots; keep the encoding on any new `open()`, `read_text()` or `write_text()`.

## Where things stand (Oct 18 2026)
- Personal plans, accounts, sync, the coach, the week outside the gym and the ready-made plans are built and tested
  (tools/test_personal_plans.py 171 checks, tools/test_accounts.py 63, server/test/run.mjs 70, tools/test_update.py 9 or 10). On Windows the Python is
  `python` (`python3` is the Store stub); the server suite needs `npm install` in server/ first.
- The Worker is deployed at https://fitpitt-api.fitpitt-api.workers.dev (Gabe's personal Cloudflare account, free plan,
  D1 database `fitpitt`), and index.html's `fitpitt-api` meta tag points at it. The release to `gh-pages` is the merge
  of `personal-plans`.
- Secrets: ADMIN_SETUP_KEY is set by Gabe with `wrangler secret put`. ANTHROPIC_API_KEY waits on the Team plan's API
  credit (claimable about Oct 17); until it is set, Build my plan answers "The coach is not set up yet" and nothing is
  charged. The real Claude API has not been called yet: the first plan build is the smoke test (server/README.md).
- Nothing is ever texted to Gabe. Without an account, the intake saves the answers and asks for an invite code, and
  Progress on a personal plan asks for a sign-in instead of offering to send the log.

## How it is built (decided with Gabe, Oct 11 2026)
- **Server:** Cloudflare Workers + D1 + one Durable Object class (server/). The app stays on GitHub Pages; the API
  lives on workers.dev with CORS for `https://gpitt-del.github.io` and bearer device tokens, no cookies.
- **Accounts:** invite-only. The admin signs in with the ADMIN_SETUP_KEY secret; he adds people and makes invite
  codes (14 days, 3 phones). A phone holding one person's log refuses another person's code until the log is erased.
- **Sync:** per-person docs (meta, active, session, scan, day, plan, intake); the newer `u` wins; phones pull by the
  server's arrival order `seq`, so a workout pushed late still arrives. The Cloud object in b.js is taken over by p.js.
- **Coach:** Fable 5.1 for plans, reviews and questions (a setting per task). Calls are **streamed** and put back
  together in coach.js (a reply held until complete was cut off by the API's front door with a 524 after about 100 s
  on the first real plan, Oct 11). Plans come back through a strict `submit_plan` tool and pass the same checks as
  the app (server/src/plan.js = n.js). A `kid` gets youth rules on top (sport first, technique before load, supervised
  max efforts allowed, landing and knee-injury prevention work, sessions fitted around practices). Jobs run in a
  Durable Object alarm so a phone can lock mid-build; every model reply is kept so a retry never pays twice. Pain
  means stop and get checked.
- **Scope (Gabe, Oct 12):** the coach covers training, cardio, nutrition, recovery and sleep and answers supplement,
  hormone and medical questions as information (evidence, typical amounts, cautions, when to see a clinician), with a
  one-line "information, not medical advice" note on drugs, hormones and conditions; it never diagnoses or changes a
  prescription and never refuses with "I'm not a doctor". Kids: food, protein, hydration and sleep only; the rest is
  for their parents. A health tip of the day rotates on Today (o.js TIPS).
- **Coach set-up (Gabe, Oct 12: accuracy over cost):** plans and weekly reviews at high effort with room to think
  (40000 and 12000 output tokens; thinking counts; 16000 was used up by thinking alone on the first real build),
  questions at medium for speed mid-workout. Model, effort and max tokens are per task in Settings → FitPitt admin;
  when the cap is hit the error says so. One streamed call gets 13 minutes (the Durable Object alarm allows 15); a call
  cut off by that limit is still billed for what had arrived, estimated from the stream. The admin form explains each
  task and offers the priced models in a dropdown.
- **First build vs. a change:** a first build is told not to review the log (it once wrote the review and never got to
  the plan) and may add up to 120 words of notes; **Change my plan** (Settings, on a personal plan) sends a note, the
  current plan and the log, and the coach starts from the plan, uses the log, and explains what changed. The notes
  show under the plan in the preview. The preview itself has **Ask the coach to change it** (comments on a plan before
  it is used; the same change request with the previewed plan), so a plan is refined in a loop, never taken as is.
- **Warm-ups (Gabe, Oct 12: every workout starts with one):** each day of a plan carries 3 to 6 warm-up lines
  (`warmup`, required by the tool schema, kept by n.js = plan.js = plancode.py, shown under the day in the preview).
  The workout screen opens with a **Warm-up** block above the first exercise (o.js `warmCard`), folded once a set is
  logged. A ready-made plan gets a generic warm-up built from what the day trains (n.js `warmFor`).
- **Money:** each call's tokens and cost are recorded, failures included. Admin screen flags anyone but Gabe over $5
  a month; the server stops a person at $20 (or their own cap) and everyone at a $150 ceiling. Unknown models are
  charged at the dearest known price; a task model without a price is refused.
- **Secrets:** ANTHROPIC_API_KEY and ADMIN_SETUP_KEY are Worker secrets Gabe sets. Never in code, the repo or a chat.
- **Workout screen (Gabe, Oct 13, built as v27):** the app's target and the coach's cue are two labelled lines, "Target:"
  and "Form:", and the coach is told cues carry no loads or rep counts. The rest beside the sets is the one number the
  stopwatch is measured against. A weight jump after a first set far past the range is sized from the Epley rep-max
  estimate (i.js `sized`), never less than a normal step, never more than 20%.
- **Session structure is the coach's call, per exercise (Gabe, Oct 18: the app does not dictate):** each exercise in a
  plan carries `rp` (true = one set to failure then `sets` mini-sets on a 20 s rest; false = straight sets). The intake
  asks "How you like a session" (Quick / Full rests / Coach's call) and the guide tells the coach to put the heavy
  compounds first as straight sets so strength shows in the log, with rest-pause on the machine, cable, isolation and
  bodyweight work after them when the person wants quick sessions. A plan with `rp` on every exercise is `structured`
  (n.js) and runs as written: `rpMode()` is off for it and Settings points to Change my plan instead of the style chips.
  plan.js `tidy` keeps `rp: false` (every other false flag means "left out"). Plans from before (no `rp`) and the
  ready-made plans follow the Settings session style, whose default for a new phone is rest-pause; a phone keeps the
  style it has. The mock Claude in server/test keys on the words badplan, capped, hopeless, refuse and stall anywhere
  in the prompt: keep them out of prompt text.
- **Tick first, type later (s.js, v27):** the tick logs a set with the reps blank and restarts the k.js stopwatch from
  zero (it turns red once the exercise's rest is up); the reps box stays marked until typed. A set still blank at
  finish is saved with the expected reps and flagged `a` (assumed); a session with assumed reps never earns a weight
  step. The automatic rest timer was retired on Oct 4 (k.js) in favour of the manual stopwatch; the tick now drives it.
- **The week outside the gym (t.js, v28, Gabe, Oct 12 and 13):** Settings → Outside the gym holds the goal (build, keep,
  cut), activity, weight and body fat (from the latest scan unless typed) and targets for steps, sleep, zone 2 minutes
  a week and Norwegian 4×4 sessions a week, all in `meta.week` (only what was set is stored). Maintenance is
  Katch-McArdle from lean mass × 1.35/1.5/1.65; calories are maintenance +300 to build or −450 to cut; protein 0.9 g/lb
  (1.0 on a cut); water half an ounce per lb. Today has a card with one row per target (`S.days`, one record per date,
  synced as the `day` kind, in backups); Progress sums the week; the coach's summary (FP_COACH.summary) gets the last
  7 days and the targets. After 10 days of calories and 4 weights over 14 days the app offers a corrected maintenance
  (±150 at most) and the person taps to accept it; the app never changes the number itself. Kids (youth plan or kid
  role): protein 0.7 g/lb, water, sleep (9 h) and steps only; no calories, no cutting, no zone 2 or 4×4. The card's own
  class is `wko`: `.wk` is the week-dot class in app.css.
- **One Plan card, two ways to a plan (v29, Gabe, Oct 18: "want the app to be consistent"):** Settings opens with one
  card, "Plan" (o.js `settingsCard`, in the place of the base app's plan dropdown, which the site no longer shows): the
  plan the phone is on and where it came from, the coach actions (p.js adds Change my plan), the code actions, and the
  ready-made plans behind one link that opens a sheet (`fpReady`). The first screen and that sheet list the ready-made
  plans in r.js order, adults then "For volleyball". The three new ready-made plans (Upper / lower, Two-day full body,
  Home dumbbells) are written in the coach's plan format in `r.js`, checked by n.js and turned into programs by
  `toProgram`, so warm-ups, cues, pictures and the weekly-step rules behave the same as on a coach plan; they carry no
  `rp`, so the Settings session style decides. `prog.ready` marks them. The older a.js programs stay as they are.
- **Waiting for the coach (v29):** the build sheet says 3 to 8 minutes and why. A build still running after its sheet
  was closed shows as a line on Today (p.js `jobBanner`, from the pending job in localStorage `fitpitt.job`) that
  reopens the sheet with the clock carried over; Open the last plan does the same while a build runs. Settings → Your
  account has **Getting started** (eight steps for a friend, `fpStart`) and the Spotify card has **How to set this up**
  (f.js `spHow`, with a copy button for the redirect URI); the invite text points at Getting started.
- **Rest tone (s.js, v30, Gabe, Oct 18):** one tone (880 Hz, half a second, plus a short buzz where the phone has one)
  the moment the rest after a tick is up, whatever the rest; the stopwatch keeps running and turns red as before. It uses
  the base app's `meta.sound` (on by default; k.js hides the old Sound setting, so s.js adds a "Rest tone" switch after
  Session style). The audio context is e.js `AC`, primed by the tick. On an iPhone the tone follows the silent switch.
  Tests hook `window.FP_ON_TONE` and move the due time with `window.FP_REST.set`. Playwright gotcha: `page.evaluate` of
  a string that ends in a function expression calls that function; end such strings with `; 0`.
- **Pictures serve a family (q.js, v31, Gabe, Oct 18: "this looks like a machine on a cable workout"):** one picture per
  h.js group, drawn for one of its names (fly = pec deck, bench = dumbbells, lateral = dumbbells, squat = no weight,
  crunch = floor crunch, rfly = no band). q.js `SHOWN_FOR` (by name) and `SHOWN` (by family) put a line under the picture
  saying what is shown and what changes for the named exercise. A name that gets its own picture later goes through a
  q.js name-to-key override, not a new h.js group (h.js groups need a sketch each).
- **Deload weeks say where to stop (s.js, v32, Gabe, Dec 5 2026):** the base target on a deload was "Keep X and stop 3 or
  4 reps short" with the grey rep numbers blanked, which read as "the app stopped updating" (he added reps instead of
  backing off, and suspected the expired API key). The s.js `aim` wrapper now writes "Deload. Keep 135 lb. Last time
  9, 8, 8, so stop around 6, 5." and puts the lower numbers (last time minus 3, at least 1, one per set of the halved
  day) in the reps boxes. Last time means the last non-deload session. Kids keep "Easy week". Targets never use the API:
  the key only powers Ask the coach, reviews and plan builds.
- **Kids:** a `kid` role with `parent_id`. Kids get the sport intake and the youth rules; their competitions (jump and
  throw tests, consistency) are not built yet.
