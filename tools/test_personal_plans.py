"""FitPitt personal plans: end-to-end checks in simulated phones (headless Chromium via Playwright).

    python3 tools/test_personal_plans.py [screenshot folder]

Serves the repository on a local port, runs every check, and prints PASS or FAIL for each.
Needs: pip install playwright (Chromium installed for it). Nothing is uploaded anywhere.
"""
import asyncio, json, os, re, sys, copy, subprocess, datetime, tempfile, socket, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import plancode
from playwright.async_api import async_playwright

def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p
PORT = free_port()
SITE = 'http://localhost:%d/' % PORT
SHOTS = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='fitpitt-shots-')
os.makedirs(SHOTS, exist_ok=True)
DL = tempfile.mkdtemp(prefix='fitpitt-dl-')
PLAN = json.load(open(HERE / 'sample-plan.json', encoding='utf-8'))  # utf-8 by name: Windows would read it as cp1252 and garble the times signs
PLAN_TEXT = json.dumps(PLAN, ensure_ascii=False, indent=1)
CODE = plancode.encode(PLAN)
results = []

def ok(name, cond, detail=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond or not detail else '  ::  ' + str(detail)[:400]), flush=True)

IPHONE = dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
              user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
ANDROID = dict(viewport={'width': 360, 'height': 780}, device_scale_factor=2, is_mobile=True, has_touch=True,
               user_agent='Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Mobile Safari/537.36')
STUBS = """
window.__shared = []; window.__copied = [];
navigator.share = d => { window.__shared.push(d); return Promise.resolve(); };
try { navigator.clipboard.writeText = t => { window.__copied.push(t); return Promise.resolve(); }; } catch (e) {}
"""
IOS_BROWSER = "Object.defineProperty(Navigator.prototype, 'standalone', { get: () => false, configurable: true });"

errors = []
def watch(page, tag):
    def on_console(m):
        if m.type == 'error' and 'Failed to load resource' not in m.text:
            errors.append((tag, m.text))
    page.on('console', on_console)
    page.on('pageerror', lambda e: errors.append((tag, 'pageerror: ' + str(e))))

async def newpage(browser, dev=IPHONE, ios_browser=False, tag='page'):
    ctx = await browser.new_context(**dev, accept_downloads=True)
    await ctx.add_init_script(STUBS)
    if ios_browser:
        await ctx.add_init_script(IOS_BROWSER)
    page = await ctx.new_page()
    watch(page, tag)
    return ctx, page

async def sheet_title(page):
    return (await page.locator('#sheet:not([hidden]) .sheet-body h2').first.inner_text()).strip()

async def shot(page, name, full=False):
    await page.wait_for_timeout(400)  # let the sheet's opening animation finish
    await page.screenshot(path=os.path.join(SHOTS, name + '.png'), full_page=full)

async def seed(page, meta=None, sessions=None, scans=None, extra=None):
    await page.goto(SITE)
    await page.evaluate("""([meta, sessions, scans, extra]) => {
      localStorage.clear();
      if (meta) localStorage.setItem('traininglog.v1', JSON.stringify({ meta, active: null, activeU: 0, sessions: sessions || [], scans: scans || [] }));
      if (extra) Object.keys(extra).forEach(k => localStorage.setItem(k, extra[k]));
    }""", [meta, sessions, scans, extra])
    await page.reload()
    await page.wait_for_selector('#app h1')

def monday(d):
    return d - datetime.timedelta(days=d.weekday())

async def fill_workout(page, reps_for=None, weight=50):
    """Logs every set of the open workout. reps_for(ei) gives the reps to type."""
    n_ex = await page.locator('#app .ex').count()
    for ei in range(n_ex):
        rows = page.locator('#app .ex[data-ei="%d"] .set' % ei)
        for si in range(await rows.count()):
            row = page.locator('#app .set[data-ei="%d"][data-si="%d"]' % (ei, si))
            if 'drop' in (await row.get_attribute('class')):
                continue
            w = row.locator('input[data-f="w"]')
            if await w.count():
                await w.fill(str(weight))
            await row.locator('input[data-f="r"]').fill(str(reps_for(ei) if reps_for else 10))
            await row.locator('.check').click()
    return n_ex

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()

        # ---------- 1. A new friend's phone: first screen and intake ----------
        ctx, page = await newpage(browser, tag='intake')
        await page.goto(SITE)
        await page.wait_for_selector('#app h1')
        h = await page.inner_text('#app')
        ok('first screen offers both personal-plan routes', 'Get a plan built for you' in h and 'I have a plan code' in h)
        brand = await page.inner_text('#brand')
        sw_v = re.search(r"const CACHE = 'fitpitt-v(\d+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
        ok('the brand bar shows FitPitt, a quote with its author, and the release version, which matches sw.js', brand.startswith('FitPitt') and '“' in brand and '—' in brand and ('v' + sw_v) in brand and await page.locator('#brand').is_visible(), (brand, sw_v))
        q1 = await page.inner_text('#brand-q'); await page.click('[data-act="fpQuote"]'); q2 = await page.inner_text('#brand-q')
        ok('tapping the quote shows the next one', q1 != q2 and '“' in q2, (q1, q2))
        cycle = []
        for _ in range(30):
            cycle.append(await page.inner_text('#brand-q')); await page.click('[data-act="fpQuote"]')
        light = [i for i, q in enumerate(cycle) if re.search(r'\((19|20)\d\d\)$', q) or 'Ronnie Coleman' in q or 'Yogi Berra' in q or 'Jack LaLanne' in q]
        gaps = [b - a for a, b in zip(light, light[1:])]
        ok('every fourth quote is a light one and film lines name the film and year', len(set(cycle)) == 27 and 'Talladega Nights (2006)' in ' '.join(cycle) and gaps and all(3 <= g <= 4 for g in gaps), (light, gaps))
        names = await page.eval_on_selector_all('#app [data-act="pickProgram"] strong', 'b => b.map(x => x.innerText)')
        ok('first screen lists the 7 ready-made plans, the new three first and the volleyball pair under their own heading', names == ['Upper / lower', 'Two-day full body', 'Home dumbbells', 'Shape', 'Muscle year', 'Volleyball power', 'Volleyball foundations'] and 'For volleyball' in await page.inner_text('#app'), names)
        ok('the three new plans pass the checker with no notes', await page.evaluate('window.FP_READY.problems') == [])
        ok('tabs hidden on the first screen', await page.locator('#tabs').is_hidden())
        await shot(page, '01-first-screen')
        await page.click('[data-act="fpIntake"]')
        ok('intake opens', await sheet_title(page) == 'Get a plan built for you')
        await shot(page, '02-intake-top')
        await page.fill('#in-name', 'Mike')
        await page.click('[data-act="fpChip"][data-q="goal"][data-v="Build muscle"]')
        await page.click('[data-act="fpSendIntake"]')
        miss = await page.eval_on_selector_all('.fp-q.fp-miss', 'els => els.map(e => e.dataset.q)')
        ok('missing answers are marked', miss == ['days', 'mins', 'where', 'exp', 'likes', 'limits'], miss)
        ok('the intake is five blocks', await page.locator('#sheet .fp-sub').count() == 5 and 'Things to work around' in await page.inner_text('#sheet'))
        ok('seven days a week is a choice', await page.locator('[data-act="fpChip"][data-q="days"][data-v="7"]').count() == 1)
        ok('text boxes allow long answers', int(await page.get_attribute('#in-likes', 'maxlength')) >= 800 and int(await page.get_attribute('#in-limits', 'maxlength')) >= 800)
        ok('nothing shared while answers are missing', await page.evaluate('window.__shared.length') == 0)
        await page.click('[data-act="fpChip"][data-q="days"][data-v="4"]')
        await page.click('[data-act="fpChip"][data-q="mins"][data-v="60 min"]')
        await page.click('[data-act="fpChip"][data-q="pace"][data-v="Quick: short rests, mini-sets after the heavy lifts"]')
        await page.click('[data-act="fpChip"][data-q="where"][data-v="Full gym"]')
        await page.click('[data-act="fpChip"][data-q="exp"][data-v="Lifting under 2 years"]')
        await page.fill('#in-limits', 'Left shoulder pinches on overhead presses')
        await page.fill('#in-likes', 'Bench press, lat pulldown, leg press, curls')
        await page.fill('#in-age', '41')
        await page.click('[data-act="fpChip"][data-q="sex"][data-v="Male"]')
        # tapping a chosen chip again clears it, then choose again
        await page.click('[data-act="fpChip"][data-q="sex"][data-v="Male"]')
        ok('tapping a chosen chip clears it', await page.get_attribute('[data-act="fpChip"][data-q="sex"][data-v="Male"]', 'aria-pressed') == 'false')
        await page.click('[data-act="fpChip"][data-q="sex"][data-v="Male"]')
        await shot(page, '03-intake-filled', full=False)
        # answers survive closing the sheet and a reload
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        await page.reload(); await page.wait_for_selector('#app h1')
        await page.click('[data-act="fpIntake"]')
        ok('answers kept after a reload', await page.input_value('#in-limits') == 'Left shoulder pinches on overhead presses'
           and await page.get_attribute('[data-act="fpChip"][data-q="days"][data-v="4"]', 'aria-pressed') == 'true')
        # The site is pointed at the API (index.html's fitpitt-api meta tag), so the intake ends in Save my answers and
        # nothing is ever texted to Gabe: the answers wait on the phone for the invite code. (tools/test_accounts.py
        # covers the signed-in path, where the coach builds the plan.)
        ok('intake button is Save my answers', (await page.inner_text('[data-act="fpSendIntake"]')).strip() == 'Save my answers')
        text = await page.evaluate('window.FP_UI.intakeText(window.FP_UI.collectIntake())')
        expect = ['FitPitt plan request', 'Name: Mike', 'Goal: Build muscle', 'Days a week: 4, about 60 min each. Session style: Quick: short rests, mini-sets after the heavy lifts', 'Where: Full gym', 'Experience: Lifting under 2 years',
                  'Injuries, pain or exercises to avoid: Left shoulder pinches on overhead presses', 'Does now and likes: Bench press, lat pulldown, leg press, curls', 'Age: 41. Sex: male']
        ok('intake text has every answer', all(x in text for x in expect), text)
        print('---- intake text ----\n' + text + '\n---------------------')
        await page.click('[data-act="fpSendIntake"]')
        await page.wait_for_function("document.querySelector('#sheet .sheet-body h2') && document.querySelector('#sheet .sheet-body h2').textContent === 'Your answers are saved'")
        ok('signed out, the answers are saved and the invite sign-in is offered', await page.locator('#sheet [data-act="fpJoin"]').count() == 1)
        ok('nothing was texted to Gabe', await page.evaluate('window.__shared.length + window.__copied.length') == 0)
        await shot(page, '03b-answers-saved', full=False)
        await ctx.close()

        # ---------- 2. Gabe pastes Claude's JSON on his phone and sends a link ----------
        ctx, page = await newpage(browser, tag='gabe-json')
        await page.goto(SITE); await page.wait_for_selector('#app h1')
        await page.click('[data-act="fpPaste"]')
        ok('paste sheet opens', await sheet_title(page) == 'Load your plan')
        await page.fill('#fp-text', 'Here is the plan:\n```json\n' + PLAN_TEXT + '\n```')
        await page.click('[data-act="fpCheck"]')
        await page.wait_for_function("document.querySelector('#sheet .sheet-body h2').textContent.indexOf('upper/lower') > 0")
        ok('fenced JSON opens the preview', (await sheet_title(page)) == "Mike's upper/lower")
        menu = await page.inner_text('#sheet .menu')
        ok('preview lists the 4 days', await page.locator('#sheet .menu h3').count() == 4)
        ok('preview shows sets and reps', 'Barbell bench press' in menu and '3 × 6–10' in menu and 'Side plank' in menu and '2 × 30–45 sec per side' in menu, menu[:300])
        ok('preview shows the plan rules', 'Look after the left shoulder.' in await page.inner_text('#sheet'))
        ok('preview notes rotating exercises', 'change from block to block' in await page.inner_text('#sheet'))
        ok('no iPhone note outside iPhone Safari', await page.locator('#sheet .notice').count() == 0)
        await shot(page, '04-preview')
        await page.click('[data-act="fpSend"]')
        await page.wait_for_function('window.__shared.length > 0')
        msg = (await page.evaluate('window.__shared[0]'))['text']
        m = re.search(r'(http\S+#plan=(FP1\.[A-Za-z0-9_-]+))', msg)
        ok('send gives a link with a code', bool(m), msg[:120])
        link, app_code = m.group(1), m.group(2)
        back = plancode.decode(app_code)
        errs, notes = plancode.check(back)
        ok('the app\'s code reads back in Python and passes its checks', not errs and back['name'] == PLAN['name'] and len(back['days']) == 4, errs)
        ok('the app\'s code keeps every exercise', [[(e['name'] if isinstance(e['name'], list) else [e['name']]), e['sets'], e['reps']] for d in back['days'] for e in d['ex']]
           == [[(e['name'] if isinstance(e['name'], list) else [e['name']]), e['sets'], e['reps'] if isinstance(e['reps'], list) else [e['reps'], e['reps']]] for d in PLAN['days'] for e in d['ex']])
        print('link length:', len(link))
        await page.click('#sheet [data-act="fpCopyCode"]')
        ok('copy the code', (await page.evaluate('window.__copied'))[-1] == app_code)
        await ctx.close()

        # ---------- 3. The friend opens the link in iPhone Safari and uses the plan ----------
        ctx, page = await newpage(browser, ios_browser=True, tag='friend-link')
        await page.goto(link)
        await page.wait_for_selector('#sheet:not([hidden]) .menu')
        ok('link opens the preview', await sheet_title(page) == "Mike's upper/lower")
        menu = await page.inner_text('#sheet .menu')
        ok("the preview shows each day's warm-up above its exercises", menu.count('Warm-up:') == 4 and '5 minutes easy on the bike or rower.' in menu, menu[:300])
        ok('link removed from the address bar', '#plan=' not in page.url)
        note = await page.inner_text('#sheet .notice')
        ok('iPhone Safari gets the Home Screen note', 'Home Screen' in note and 'Copy the code' in note)
        await shot(page, '05-link-preview-iphone')
        await page.click('#sheet .notice [data-act="fpCopyCode"]')
        ok('copy the code from the note', (await page.evaluate('window.__copied'))[-1] == app_code)
        async with page.expect_navigation():
            await page.click('[data-act="fpUse"]')
        await page.wait_for_selector('#app .hero h1')
        ok('after loading, Today shows day A of the plan', (await page.inner_text('#app .hero h1')) == 'Upper 1')
        toast = await page.inner_text('#toast')
        ok('a toast confirms the plan', toast.startswith('Plan loaded.'), toast)
        ok('Today lists 7 exercises', await page.locator('#app .preview li').count() == 7)
        st = await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).meta")
        ok('phone is on the personal plan', st['program'] == 'mine')
        exp_start = monday(datetime.date.today()) + (datetime.timedelta(days=7) if datetime.date.today().weekday() else datetime.timedelta(0))
        ok('a new phone starts its year at the next Monday', st['startDate'] == exp_start.isoformat(), st['startDate'])
        await shot(page, '06-today-after-load')
        day_btns = await page.eval_on_selector_all('#app .dayswitch button', 'b => b.map(x => x.innerText.replace(/\\s+/g, " ").trim())')
        ok('day switch shows the 4 days', day_btns == ['A Upper 1', 'B Lower 1', 'C Upper 2', 'D Lower 2'], day_btns)
        ok('four days fit the screen, no sideways scroll', await page.evaluate('document.documentElement.scrollWidth <= innerWidth'), await page.evaluate('[document.documentElement.scrollWidth, innerWidth]'))
        await page.click('[data-act="pickDay"][data-d="D"]')
        bg = await page.evaluate("getComputedStyle(document.querySelector('.btn.primary')).backgroundColor")
        ok('day D has its own colour', bg in ('rgb(46, 155, 87)',), bg)
        today_text = await page.inner_text('#app')
        ok('hold shows seconds per side', '2 × 30–45 sec per side' in today_text)
        await page.click('[data-act="pickDay"][data-d="A"]')
        # Plan tab
        await page.click('#tabs [data-tab="plan"]')
        rules = await page.inner_text('#app .rules')
        ok('Plan tab: 7 blocks', await page.locator('#app details.block').count() == 7)
        ok('Plan tab: plan rules plus the app rules', all(x in rules for x in ['Log every working set.', 'One step a week.', 'Look after the left shoulder.', 'Rest about 2 minutes', 'Deload week:', 'Pain is a stop sign.']), rules)
        ok('Plan tab: weekly-step wording applied', 'the weight goes up the following week.' in rules and 'add weight next time' not in rules)
        vol = await page.inner_text('#app .vol')
        ok('Plan tab: weekly sets counted', 'Chest' in vol and 'Hamstrings' in vol, vol[:200])
        await shot(page, '07-plan-tab', full=True)
        # rotation 2 names appear in block 2
        b2 = await page.eval_on_selector('#app details.block:nth-of-type(2)', 'e => e.textContent')
        ok('block 2 uses rotation 2 names', 'Flat DB press' in b2 and 'Hack squat' in b2, b2[:200])
        # Body tab and the photo reader
        await page.click('#tabs [data-tab="body"]')
        ok('Body tab for scans', 'Body composition' in await page.inner_text('#app'))
        await page.click('#app [data-act="addScan"]')
        ok('photo reader buttons on the scan form', await page.locator('#sheet [data-act="scanShoot"]').count() == 1 and await page.locator('#sheet [data-act="scanPick"]').count() == 1)
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        # Settings
        await page.click('#tabs [data-tab="settings"]')
        card = await page.inner_text('#fp-set')
        ok('Settings has one Plan card: the plan, where it came from, the coach and code actions, the ready-made link', card.startswith('Plan') and "Mike's upper/lower" in card and 'Made for Mike on Oct 11, 2026.' in card and 'Get a new plan built' in card and "Copy this plan's code" in card and 'Load a plan code' in card and 'Or start from a ready-made plan' in card, card)
        ok('the old plan dropdown is gone', await page.locator('#program').count() == 0)
        ok('the Plan card is the first setting', await page.evaluate("document.querySelector('#app .setting').id === 'fp-set'"))
        await shot(page, '08-settings')
        await page.click('[data-act="fpMyCode"]')
        ok("copy this plan's code", (await page.evaluate('window.__copied'))[-1] == app_code)
        # A workout on day A
        await page.click('#tabs [data-tab="today"]')
        tip1 = await page.inner_text('#app .fp-tip')
        ok('Today shows a tip of the day', tip1.lower().startswith('tip of the day') and len(tip1) > 40, tip1)
        await page.click('#app .fp-tip'); tip2 = await page.inner_text('#app .fp-tip')
        ok('tapping the tip shows the next one', tip1 != tip2, (tip1[:40], tip2[:40]))
        await page.click('[data-act="start"]')
        await page.wait_for_selector('#app .ex')
        ok('no tip inside a workout', await page.locator('#app .fp-tip').count() == 0)
        ok('workout has 7 exercises', await page.locator('#app .ex').count() == 7)
        warm = await page.inner_text('#app #fp-warm')
        ok("the workout opens with the plan's own warm-up for day A", await page.evaluate("document.querySelector('#fp-warm').open") and warm.startswith('Warm-up')
           and '5 minutes easy on the bike or rower.' in warm and 'Bench: 2 light sets' in warm, warm)
        ok('the warm-up sits above the first exercise', await page.evaluate("document.querySelector('#fp-warm').compareDocumentPosition(document.querySelector('#app .ex')) & 4"))
        await shot(page, '09-workout')
        await fill_workout(page, reps_for=lambda ei: 10)
        ok('once a set is logged the warm-up folds', await page.evaluate("!document.querySelector('#fp-warm').open"))
        await page.click('[data-act="finish"]')
        await page.wait_for_selector('#app .hero h1')
        sess = await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).sessions")
        ok('workout saved under the personal plan', len(sess) == 1 and sess[0]['prog'] == 'mine' and len(sess[0]['ex']) == 7, sess[:1])
        ok('next in rotation is day B', (await page.inner_text('#app .hero h1')) == 'Lower 1')
        # Progress tab, signed out on a personal plan: the coach button asks for a sign-in, it never texts the log to Gabe
        await page.click('#tabs [data-tab="progress"]')
        ok('Progress: signed out, the coach button is a sign-in prompt', await page.locator('[data-act="coachShare"]').count() == 0
           and (await page.locator('#app [data-act="fpJoin"]').inner_text()).strip() == 'Sign in for a coach review')
        await page.click('#app [data-act="fpJoin"]')
        ok('Progress: the prompt opens the invite sign-in', await sheet_title(page) == 'Sign in with an invite')
        ok('Progress: nothing was texted to Gabe', await page.evaluate('window.__shared.length') == 0)
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        # Backup carries the plan
        await page.click('#tabs [data-tab="settings"]')
        async with page.expect_download() as dl_info:
            await page.click('[data-act="exportJson"]')
        dl = await dl_info.value
        path = os.path.join(DL, 'backup.json')
        await dl.save_as(path)
        bk = json.load(open(path, encoding='utf-8'))
        ok('backup file holds the plan', bk.get('plan', {}).get('plan', {}).get('name') == "Mike's upper/lower" and bk['plan']['code'] == app_code)
        # Erase everything removes the plan
        await page.click('[data-act="askErase"]')
        await page.click('#sheet [data-act="erase"]')
        await page.wait_for_selector('#app h1')
        ok('erase: back to the first screen without the plan', await page.locator('#app [data-p="mine"]').count() == 0 and 'Get a plan built for you' in await page.inner_text('#app'))
        ok('erase: plan and answers gone from storage', await page.evaluate("localStorage.getItem('fitpitt.plan') === null && localStorage.getItem('fitpitt.intake') === null"))
        await ctx.close()

        # ---------- 4. Restore that backup on another phone ----------
        ctx, page = await newpage(browser, dev=ANDROID, tag='restore')
        await page.goto(SITE); await page.wait_for_selector('#app h1')
        await page.click('[data-act="pickProgram"][data-p="shape"]')
        # a ready-made plan gets a generic warm-up built from what the day trains
        await page.click('[data-act="start"]')
        await page.wait_for_selector('#app .ex')
        warm = await page.inner_text('#app #fp-warm')
        ok('a ready-made plan opens its workout with a generic warm-up for the day', warm.startswith('Warm-up') and '3 to 5 minutes easy' in warm
           and 'Bodyweight squats' in warm and 'Arm circles' in warm and 'First exercise: two light sets' in warm, warm)
        await page.click('[data-act="askDiscard"]')
        await page.click('#sheet [data-act="discard"]')
        await page.wait_for_selector('#app .hero h1')
        await page.click('#tabs [data-tab="settings"]')
        async with page.expect_navigation():
            await page.set_input_files('#importFile', path)
        await page.wait_for_selector('#app .hero h1')
        meta = await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).meta")
        ok('restore brings back the plan and the workout', meta['program'] == 'mine' and (await page.inner_text('#app .hero h1')) == 'Lower 1', meta['program'])
        ok('restore toast', 'with your plan' in await page.inner_text('#toast'))
        await ctx.close()

        # ---------- 5. Gabe's own phone: an existing log is not disturbed ----------
        ctx, page = await newpage(browser, tag='gabe-own')
        start = (monday(datetime.date.today()) - datetime.timedelta(days=7)).isoformat()
        d1 = (monday(datetime.date.today()) - datetime.timedelta(days=7)).isoformat()
        build_sess = [{'id': 's1', 'prog': 'build', 'day': 'A', 'date': d1, 'startedAt': 1, 'endedAt': 2, 'dur': 3600, 'block': 1, 'week': 1, 'wib': 1, 'deload': False, 'rot': 1, 'note': '', 'u': 1,
                       'ex': [{'slot': 'A1', 'name': 'Flat DB press', 'g': 'chest', 'lo': 6, 'hi': 10, 'bw': False, 'sets': [{'w': 80, 'r': 8, 't': 60}, {'w': 80, 'r': 7, 't': 300}]}]}]
        await seed(page, meta={'v': 1, 'program': 'build', 'startDate': start, 'paused': [], 'priority': ['sdelt'], 'restC': 150, 'restI': 75, 'restRp': 20, 'style': 'std', 'sound': True, 'effort': 'all', 'names': {'build:1:A9': 'Lean-away lateral raise'}, 'lastBackup': 0, 'resetAt': 0, 'u': 1}, sessions=build_sess)
        ok("Gabe's plan opens as before", (await page.inner_text('#app .hero h1')) in ('Chest + arms', 'Back + shoulders', 'Legs + abs'))
        await page.click('#tabs [data-tab="settings"]')
        card = await page.inner_text('#fp-set')
        ok('on a ready-made plan the card says so and offers the coach', card.startswith('Plan') and 'Muscle year. Ready-made.' in card and 'Get a plan built for you' in card and 'I have a plan code' in card and 'Switch to another ready-made plan' in card, card)
        await page.click('#fp-set [data-act="fpPaste"]')
        await page.fill('#fp-text', CODE)
        await page.click('[data-act="fpCheck"]')
        await page.wait_for_selector('#sheet .menu')
        ok('a Python-made code opens', (await sheet_title(page)) == "Mike's upper/lower")
        ok('preview says the log stays', 'Your log stays' in await page.inner_text('#sheet'))
        async with page.expect_navigation():
            await page.click('[data-act="fpUse"]')
        await page.wait_for_selector('#app .hero h1')
        meta = await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).meta")
        ok('existing log keeps its start date and swaps', meta['program'] == 'mine' and meta['startDate'] == start and meta['names'] == {'build:1:A9': 'Lean-away lateral raise'}, meta)
        ok('switching plans clears priority muscles, as the Settings list does', meta['priority'] == [], meta['priority'])
        await page.click('#tabs [data-tab="settings"]')
        await page.click('#fp-set [data-act="fpReady"]')
        await page.wait_for_selector('#sheet:not([hidden]) .pick')
        sh = await page.inner_text('#sheet')
        ok('the ready-made sheet lists the seven plans in two groups and no personal plan', sh.startswith('Ready-made plans') and 'For volleyball' in sh and await page.locator('#sheet [data-act="fpPickReady"]').count() == 7 and "Mike's" not in sh, sh[:200])
        await page.click('#sheet [data-act="fpPickReady"][data-p="build"]')
        await page.wait_for_timeout(300)
        ok('picking one closes the sheet, switches the plan and says so', await page.locator('#sheet').is_hidden() and 'Plan changed to Muscle year.' in await page.inner_text('#toast') and (await page.evaluate("S.meta.program")) == 'build')
        await page.click('#tabs [data-tab="progress"]')
        ok('switching back shows his own workouts', '1 workout logged' in await page.inner_text('#app .hero'))
        await page.click('#tabs [data-tab="settings"]')
        card = await page.inner_text('#fp-set')
        ok('back on his plan, the card offers the way back to the saved personal plan', "Back to Mike's upper/lower" in card and 'Muscle year. Ready-made.' in card, card)
        await page.click('#fp-set [data-act="pickProgram"][data-p="mine"]')
        ok('and that button restores it', (await page.evaluate("S.meta.program")) == 'mine' and (await page.inner_text('#app .hero h1')) in ('Upper 1', 'Lower 1', 'Upper 2', 'Lower 2'))
        await ctx.close()

        # ---------- 4b. v29: a ready-made plan written in the coach's format runs like a coach plan ----------
        ctx, page = await newpage(browser, tag='ready')
        await page.goto(SITE); await page.wait_for_selector('#app h1')
        await page.click('[data-act="pickProgram"][data-p="ul"]')
        await page.wait_for_selector('#app .hero h1')
        ok('Upper / lower opens on day A with its own line', (await page.inner_text('#app .hero h1')) == 'Upper 1' and (await page.evaluate("P().ready === true && P().perWeek === 4 && P().warm.A.length === 3")))
        await page.click('[data-act="pickDay"][data-d="B"]')
        pv = await page.inner_text('#app .preview')
        ok('the preview shows the plan\'s own exercises with rest-pause on the isolation work (the default style)', 'Hack squat' in pv and 'Romanian deadlift' in pv and '+ 2 mini' in pv and 'Bulgarian split squat' in pv, pv[:400])
        await page.click('[data-act="start"]'); await page.wait_for_selector('#app .ex')
        warm = await page.inner_text('#fp-warm')
        ok('the workout opens with the plan\'s own warm-up', 'Bodyweight squats' in warm and 'leg swings' in warm, warm)
        ok('Target and Form lines show for a ready-made exercise', 'Form:' in await page.inner_text('#app .ex[data-ei="0"]') and 'knees track over the toes' in await page.inner_text('#app .ex[data-ei="0"]'))
        await page.click('.how[data-name="Hack squat"]')
        await page.wait_for_selector('.sheet-body .sk-img')
        ok('the how-to sheet shows the picture for Hack squat', await page.locator('.sheet-body img.sk-img[src="img/hack.webp"]').count() == 1)
        await page.click('.sheet-body [data-act="closeSheet"]')
        await page.click('#tabs [data-tab="settings"]')
        st = await page.inner_text('#app')
        ok('Settings on a ready-made plan keeps the session style chips (no coach to ask)', 'Rest-pause' in st and 'Straight sets' in st and 'Your coach chose' not in st)
        await ctx.close()

        # ---------- 6. Targets on a personal plan follow the app's rules ----------
        ctx, page = await newpage(browser, tag='targets')
        mon = monday(datetime.date.today())
        start = (mon - datetime.timedelta(days=14)).isoformat()
        wk1 = (mon - datetime.timedelta(days=14)).isoformat()
        stored = json.dumps({'plan': PLAN, 'code': CODE, 'at': 1})
        def sess(i, date, sets):
            return {'id': 's%d' % i, 'prog': 'mine', 'day': 'A', 'date': date, 'startedAt': i, 'endedAt': i + 1, 'dur': 3000, 'block': 1, 'week': 1, 'wib': 1, 'deload': False, 'rot': 1, 'note': '', 'u': 1,
                    'ex': [{'slot': 'A1', 'name': 'Barbell bench press', 'g': 'chest', 'lo': 6, 'hi': 10, 'bw': False, 'sets': sets},
                           {'slot': 'A2', 'name': 'Lat pulldown', 'g': 'back', 'lo': 8, 'hi': 12, 'bw': False, 'sets': [{'w': 120, 'r': 6, 't': 1}, {'w': 120, 'r': 5, 't': 2}, {'w': 120, 'r': 5, 't': 3}]}]}
        sessions = [sess(1, wk1, [{'w': 135, 'r': 10, 't': 1}, {'w': 135, 'r': 10, 't': 2}, {'w': 135, 'r': 10, 't': 3}])]
        await seed(page, meta={'v': 1, 'program': 'mine', 'startDate': start, 'paused': [], 'priority': [], 'restC': 150, 'restI': 75, 'restRp': 20, 'style': 'std', 'sound': True, 'effort': 'last', 'names': {}, 'lastBackup': 0, 'resetAt': 0, 'u': 1},
                   sessions=sessions, extra={'fitpitt.plan': stored})
        await page.click('[data-act="pickDay"][data-d="A"]')
        pv = await page.inner_text('#app .preview')
        ok('earned in week 1, the bench goes up in week 3', 'Add weight: 140 lb' in pv, pv[:300])
        ok('too heavy for the range, the pulldown drops', 'Too heavy for 8 to 12 reps. Drop to' in pv, pv[:500])
        await page.click('[data-act="start"]')
        await page.wait_for_selector('#app .ex')
        w0 = await page.input_value('#app .set[data-ei="0"][data-si="0"] input[data-f="w"]')
        ok('the workout fills in the new weight', w0 == '140', w0)
        await page.evaluate('window.scrollTo(0, 900)'); await page.wait_for_timeout(150)
        pin = await page.evaluate("""() => { const b = document.querySelector('#brand').getBoundingClientRect(), w = document.querySelector('.wk-head').getBoundingClientRect();
          return { brandTop: Math.round(b.top), brandH: Math.round(b.height), wkTop: Math.round(w.top), scrolled: scrollY, var: getComputedStyle(document.documentElement).getPropertyValue('--brand-h') }; }""")
        ok('the brand bar stays pinned at the top mid-workout and the workout header sits under it', pin['scrolled'] > 500 and pin['brandTop'] == 0 and pin['brandH'] > 40 and abs(pin['wkTop'] - pin['brandH']) <= 1, pin)
        await shot(page, '10b-pinned-brand')
        # Exercise pictures (q.js): a rendered picture where one exists, the h.js sketch where not; the three lists agree.
        await page.evaluate('window.scrollTo(0, 0)')
        await page.click('.how[data-name="Barbell bench press"]')
        await page.wait_for_selector('.sheet-body .sk-img')
        pic = await page.evaluate("""() => { const b = document.querySelector('.sheet-body'), i = b.querySelector('.sk-img'); return { src: i.getAttribute('src'), loaded: i.complete && i.naturalWidth, sketch: !!b.querySelector('.sk'), w: i.getBoundingClientRect().width }; }""")
        ok('the how-to sheet shows the rendered picture for a bench press and no sketch', pic['src'] == 'img/bench.webp' and pic['loaded'] and not pic['sketch'] and pic['w'] > 200, pic)
        await shot(page, '10c-howto-picture')
        await page.click('.sheet-body [data-act="closeSheet"]')
        await page.click('.how[data-name="Seated cable row"]')
        await page.wait_for_selector('.sheet-body .sk')
        ok('an exercise with no picture yet keeps its sketch', await page.evaluate("!document.querySelector('.sheet-body .sk-img') && !!document.querySelector('.sheet-body .sk')"))
        await page.click('.sheet-body [data-act="closeSheet"]')
        q_pics = set(re.findall(r"'([a-z0-9_]+)'", re.search(r'const PICS = \[(.*?)\];', (ROOT / 'q.js').read_text(encoding='utf-8'), re.S).group(1)))
        sw_pics = set(re.findall(r"'([a-z0-9_]+)'", re.search(r'const PICS = \[(.*?)\];', (ROOT / 'sw.js').read_text(encoding='utf-8'), re.S).group(1)))
        files = set(p.stem for p in (ROOT / 'img').glob('*.webp'))
        ok('q.js, sw.js and the img folder list the same pictures', q_pics == sw_pics == files and len(files) >= 60, (len(q_pics), len(sw_pics), len(files), q_pics ^ files, sw_pics ^ files))
        ok('every picture is small enough for the offline cache', all(p.stat().st_size < 60000 for p in (ROOT / 'img').glob('*.webp')), max(p.stat().st_size for p in (ROOT / 'img').glob('*.webp')))
        # v31: a picture drawn for one name in a family says what is shown when another name uses other equipment
        await page.click('.how[data-name="Cable lateral raise"]')
        await page.wait_for_selector('.sheet-body .sk-img')
        cap = await page.evaluate("""() => { const b = document.querySelector('.sheet-body'), c = b.querySelector('.sk-cap'); return { img: b.querySelector('.sk-img').dataset.key, cap: c ? c.textContent : '' }; }""")
        ok('Cable lateral raise shows the family picture with a caption saying it was drawn with dumbbells and what changes', cap['img'] == 'lateral' and cap['cap'].startswith('Shown with dumbbells.') and 'low pulley' in cap['cap'], cap)
        await page.click('.sheet-body [data-act="closeSheet"]')
        names = await page.evaluate("Object.keys(window.FP_SHOWN.SHOWN_FOR)")
        ok('every captioned name is a real exercise name with a picture', all(await page.evaluate("ns => ns.map(n => !!window.FP_PICS.includes((window.FP_SKOF || {})[n]))", names)) and len(names) >= 24, names)
        ok('the name the picture was drawn for gets no caption', await page.evaluate("!window.FP_SHOWN.SHOWN_FOR['Pec deck'] && !window.FP_SHOWN.SHOWN_FOR['DB lateral raise'] && !window.FP_SHOWN.SHOWN_FOR['Flat DB press']"))
        await ctx.close()

        # ---------- 7. Bad codes get plain reasons ----------
        ctx, page = await newpage(browser, tag='errors')
        await page.goto(SITE); await page.wait_for_selector('#app h1')
        await page.click('[data-act="fpPaste"]')
        async def try_text(t):
            await page.fill('#fp-text', t)
            await page.click('[data-act="fpCheck"]')
            await page.wait_for_timeout(250)
            return await page.inner_text('#fp-err') if await page.locator('#fp-err').count() else ''
        e1 = await try_text('hello there')
        ok('random text: says what a code looks like', 'starts with FP1' in e1, e1)
        e2 = await try_text(CODE[:200])
        ok('cut-off code: says to copy it again', 'cut off' in e2, e2)
        bad = {'fitpitt': 1, 'name': '', 'days': [{'name': 'X', 'ex': [{'name': 'Bench', 'g': 'chest', 'sets': 0, 'reps': [10, 5]}]}]}
        e3 = await try_text(json.dumps(bad))
        ok('broken plan: lists each problem', 'needs a name' in e3 and 'sets must be' in e3 and 'reps must be' in e3, e3)
        await shot(page, '10-paste-errors')
        e4 = await try_text('{"fitpitt": 2, "name": "x", "days": []}')
        ok('newer format: asks to update the app', 'newer FitPitt' in e4, e4)
        curly = PLAN_TEXT.replace('"', '“', 1)  # one curly quote, as a phone keyboard might leave
        curly = re.sub(r'"([^"]*)"', '“\\1”', PLAN_TEXT)
        await page.fill('#fp-text', curly)
        await page.click('[data-act="fpCheck"]')
        await page.wait_for_selector('#sheet .menu', timeout=3000)
        ok('curly quotes are forgiven', (await sheet_title(page)) == "Mike's upper/lower")
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        await page.click('[data-act="fpPaste"]')
        wrapped = CODE[:60] + '\n' + CODE[60:700] + ' \n ' + CODE[700:]
        await page.fill('#fp-text', 'Your FitPitt plan:\n' + wrapped)
        await page.click('[data-act="fpCheck"]')
        await page.wait_for_selector('#sheet .menu', timeout=3000)
        ok('a code broken over lines still opens', (await sheet_title(page)) == "Mike's upper/lower")
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        await page.click('[data-act="fpPaste"]')
        await page.fill('#fp-text', "Here's your plan: " + CODE + "\nLet me know how the first week goes.")
        await page.click('[data-act="fpCheck"]')
        await page.wait_for_selector('#sheet .menu', timeout=3000)
        ok('a code with the rest of the message around it opens', (await sheet_title(page)) == "Mike's upper/lower")
        # a link pasted in, with an injected tag in a name, is defused
        evil = copy.deepcopy(PLAN); evil['name'] = 'Mike <img src=x onerror=alert(1)>'; evil['days'][0]['name'] = '<b>Upper</b>'
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        await page.click('[data-act="fpPaste"]')
        await page.fill('#fp-text', SITE + '#plan=' + plancode.encode(evil))
        await page.click('[data-act="fpCheck"]')
        await page.wait_for_selector('#sheet .menu', timeout=3000)
        ok('angle brackets never reach the page', await page.locator('#sheet img').count() == 0 and (await sheet_title(page)) == 'Mike img src=x onerror=alert(1)')
        await ctx.close()

        # ---------- 8. A six-day plan: day colours D to F ----------
        six = copy.deepcopy(PLAN); six['name'] = 'Six-day test'; six['perWeek'] = 6
        six['days'] = six['days'] + [dict(six['days'][0], name='Upper 3', short='Upper 3'), dict(six['days'][1], name='Lower 3', short='Lower 3')]
        ctx, page = await newpage(browser, dev=ANDROID, tag='six')
        await seed(page, meta={'v': 1, 'program': 'mine', 'startDate': monday(datetime.date.today()).isoformat(), 'paused': [], 'priority': [], 'restC': 150, 'restI': 75, 'restRp': 20, 'style': 'std', 'sound': True, 'effort': 'last', 'names': {}, 'lastBackup': 0, 'resetAt': 0, 'u': 1},
                   extra={'fitpitt.plan': json.dumps({'plan': six, 'code': '', 'at': 1})})
        cols = {}
        for d in 'DEF':
            await page.click('[data-act="pickDay"][data-d="%s"]' % d)
            cols[d] = await page.evaluate("getComputedStyle(document.querySelector('.btn.primary')).backgroundColor")
        ok('days D, E and F each get a colour', len(set(cols.values())) == 3 and 'rgb(23, 33, 43)' not in cols.values(), cols)
        await page.click('[data-act="pickDay"][data-d="F"]')
        ok('six days fit the screen, no sideways scroll', await page.evaluate('document.documentElement.scrollWidth <= innerWidth'), await page.evaluate('[document.documentElement.scrollWidth, innerWidth]'))
        await shot(page, '11-six-day')
        ok('six-day plan: streak and week notices still work', await page.locator('#app .hero h1').inner_text() == 'Lower 3')
        await ctx.close()

        # ---------- 8b. Day names with no spaces stay inside their cards (Gabe, Oct 12) ----------
        tight = copy.deepcopy(PLAN); tight['name'] = 'Tight names test'
        for d, short in zip(tight['days'], ['Upper-Push/Shoulder', 'Lower(Quads+Glutes)', 'Pull+Arms+Core', 'Hamstrings/Glutes']):
            d['short'] = short
        ctx, page = await newpage(browser, dev=ANDROID, tag='tight')
        await seed(page, meta={'v': 1, 'program': 'mine', 'startDate': monday(datetime.date.today()).isoformat(), 'paused': [], 'priority': [], 'restC': 150, 'restI': 75, 'restRp': 20, 'style': 'std', 'sound': True, 'effort': 'last', 'names': {}, 'lastBackup': 0, 'resetAt': 0, 'u': 1},
                   extra={'fitpitt.plan': json.dumps({'plan': tight, 'code': '', 'at': 1})})
        fit = await page.evaluate("""() => { const ds = document.querySelector('.dayswitch'); const r = ds.getBoundingClientRect();
          const out = [...ds.children].map(b => { const q = b.getBoundingClientRect(); const t = b.querySelector('span:last-child').getBoundingClientRect(); return [q.right <= r.right + 0.5, t.right <= q.right - 2, b.scrollWidth <= b.clientWidth]; });
          return { ok: out.every(x => x.every(Boolean)), out, page: document.documentElement.scrollWidth <= innerWidth }; }""")
        ok('day cards with unbreakable names stay inside the screen and their borders', fit['ok'] and fit['page'], fit)
        await shot(page, '11b-tight-day-names')
        await ctx.close()

        # ---------- 8c. v27: sized weight step, Target/Form lines, exact rest, no rest-pause on a coach plan, tick first ----------
        ctx, page = await newpage(browser, tag='v27')
        mon = monday(datetime.date.today())
        start = (mon - datetime.timedelta(days=14)).isoformat()
        big = {'id': 'big', 'prog': 'mine', 'day': 'A', 'date': (mon - datetime.timedelta(days=14)).isoformat(), 'startedAt': 1, 'endedAt': 2, 'dur': 3000, 'block': 1, 'week': 1, 'wib': 1, 'deload': False, 'rot': 1, 'note': '', 'u': 1,
               'ex': [{'slot': 'A1', 'name': 'Barbell bench press', 'g': 'chest', 'lo': 6, 'hi': 10, 'bw': False, 'sets': [{'w': 115, 'r': 18, 't': 1}, {'w': 115, 'r': 12, 't': 2}, {'w': 115, 'r': 9, 't': 3}]}]}
        await seed(page, meta={'v': 1, 'program': 'mine', 'startDate': start, 'paused': [], 'priority': [], 'restC': 150, 'restI': 75, 'restRp': 20, 'style': 'rp', 'sound': True, 'effort': 'last', 'names': {}, 'lastBackup': 0, 'resetAt': 0, 'u': 1},
                   sessions=[big], extra={'fitpitt.plan': json.dumps({'plan': PLAN, 'code': CODE, 'at': 1})})
        await page.click('[data-act="pickDay"][data-d="A"]')
        pv = await page.inner_text('#app .preview')
        ok('a first set far past the range earns a jump sized from the rep max, not +5', 'Add weight: 140 lb' in pv, pv[:300])
        ok('the rep-max sizing is capped and floored', await page.evaluate('[FP_SIZED(115, 18, 10), FP_SIZED(115, 12, 10), FP_SIZED(100, 30, 8), FP_SIZED(15, 20, 12)]') == [140, 120, 120, 17.5])
        await page.click('[data-act="start"]'); await page.wait_for_selector('#app .ex')
        lines = await page.evaluate("""() => [...document.querySelectorAll('#app .ex')].slice(0, 3).map(x => ({ meta: x.querySelector('.ex-meta').innerText.replace(/\\s+/g, ' '), aim: [...x.querySelectorAll('.ex-aim')].map(p => p.innerText.replace(/\\s+/g, ' ')) }))""")
        await shot(page, '12-v27-workout')
        ok('the target and the form cue are two labelled lines', lines[2]['aim'][0].startswith('Target:') and lines[2]['aim'][1].startswith('Form: Elbows about 45'), lines[2])
        ok('the rest shown is one number, not a range', 'rest 2:00' in lines[0]['meta'] and ' to ' not in lines[0]['meta'] and 'min' not in lines[0]['meta'], lines[0]['meta'])
        ok('with rest-pause on, a coach plan keeps straight sets on the long-rest lifts (rest capped at 2:00) and mini-sets on the short-rest ones', 'mini' not in lines[0]['meta'] and 'rest 2:00' in lines[0]['meta'] and await page.locator('#app .set.drop').count() > 0, lines[0]['meta'])
        await page.evaluate("localStorage.setItem('fitpitt.stopwatch', JSON.stringify({ on: false, start: 0, acc: 90000 }))")  # a stale stopwatch reading
        await page.click('[data-act="toggleSet"] >> nth=0')  # reps blank
        tick = await page.evaluate("""() => { const r = document.querySelector('#app .set[data-ei="0"][data-si="0"]'), sw = JSON.parse(localStorage.getItem('fitpitt.stopwatch')); return { done: r.classList.contains('done'), want: r.querySelector('input[data-f="r"]').classList.contains('want'), swOn: sw.on, swFresh: sw.acc === 0 && Date.now() - sw.start < 3000, shows: document.getElementById('sw').textContent }; }""")
        ok('the tick logs a set with the reps blank, restarts the stopwatch from zero and marks the reps box', tick['done'] and tick['want'] and tick['swOn'] and tick['swFresh'], tick)
        await page.fill('#app .set[data-ei="0"][data-si="0"] input[data-f="r"]', '9')
        ok('typing the reps afterwards clears the mark and is kept', await page.evaluate("""() => { const r = document.querySelector('#app .set[data-ei="0"][data-si="0"] input[data-f="r"]'); return !r.classList.contains('want') && JSON.parse(localStorage.getItem('traininglog.v1')).active.ex[0].sets[0].r === 9; }"""))
        # v30: one tone when the rest is up, then quiet until the next set is logged
        await page.evaluate("window.__tones = 0; window.FP_ON_TONE = () => { window.__tones++; }; 0")  # ends in 0: Playwright calls a function it is handed
        ok('the tick set a rest to wait for and no tone has played yet', await page.evaluate("window.FP_REST.due() > Date.now() && window.__tones === 0"))
        await page.evaluate("window.FP_REST.set(Date.now() - 10)"); await page.wait_for_timeout(1400)
        ok('when the rest is up the stopwatch turns red and one tone plays', await page.evaluate("document.getElementById('sw').classList.contains('late') && window.__tones === 1"), await page.evaluate("window.__tones"))
        await page.wait_for_timeout(1400)
        ok('it does not play again while the stopwatch keeps running', await page.evaluate("window.__tones === 1"))
        await page.click('#app .set[data-ei="0"][data-si="1"] [data-act="toggleSet"]')  # second set, left blank
        ok('the next tick starts a new rest, red off, ready to tone again', await page.evaluate("window.FP_REST.due() > Date.now() && !document.getElementById('sw').classList.contains('late')"))
        await page.click('[data-act="finish"]'); await page.wait_for_selector('#app .hero h1')
        await page.click('#tabs [data-tab="settings"]')
        ok('Settings has the Rest tone switch, on by default, after Session style', await page.evaluate("(() => { const c = document.getElementById('restTone'); if (!c || !c.checked) return false; const prev = c.closest('.setting').previousElementSibling; return /Session style/.test(prev.textContent); })()"))
        await page.uncheck('#restTone'); await page.wait_for_timeout(200)
        ok('switching it off is saved', await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).meta.sound === false"))
        await page.check('#restTone'); await page.wait_for_timeout(300)
        ok('switching it on plays the tone once as a sample', await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).meta.sound === true && window.__tones === 2"), await page.evaluate("window.__tones"))
        await page.click('#tabs [data-tab="today"]')
        last = await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).sessions.slice(-1)[0].ex[0].sets")
        ok('a set still blank at finish is saved with the bottom of the range (no placeholder after a weight jump) and flagged assumed', len(last) == 2 and last[0]['r'] == 9 and not last[0].get('a') and last[1]['r'] == 6 and last[1].get('a') is True, last)
        # A session whose sets all hit the top of the range, but one of them assumed: no weight step.
        await page.evaluate("""() => { const d = JSON.parse(localStorage.getItem('traininglog.v1')); const s = d.sessions[d.sessions.length - 1]; s.ex[0].sets = [{ w: 140, r: 10, t: 0 }, { w: 140, r: 10, t: 1, a: true }, { w: 140, r: 10, t: 2 }]; localStorage.setItem('traininglog.v1', JSON.stringify(d)); }""")
        await page.reload(); await page.wait_for_selector('#app h1')
        await page.click('[data-act="pickDay"][data-d="A"]')
        pv = await page.inner_text('#app .preview')
        ok('assumed reps never earn a weight step', 'assumed, not typed' in pv and 'Add weight' not in pv.split('Lat pulldown')[0], pv.split('Lat pulldown')[0])
        # Rest-pause is the default for a new phone; a phone keeps the style it has.
        await page.evaluate("() => { const d = JSON.parse(localStorage.getItem('traininglog.v1')); delete d.meta.style; localStorage.setItem('traininglog.v1', JSON.stringify(d)); }")
        await page.reload(); await page.wait_for_selector('#app h1')
        ok('a phone with no style set gets rest-pause', await page.evaluate("S.meta.style === 'rp'"))
        await page.click('[data-tab="settings"]'); await page.click('[data-act="setStyle"][data-v="std"]')
        await page.reload(); await page.wait_for_selector('#app h1')
        ok('straight sets chosen in Settings is kept across reloads', await page.evaluate("S.meta.style === 'std'"))
        await ctx.close()

        # ---------- 8d. A plan written with rp on every exercise runs as the coach wrote it, whatever the Settings style ----------
        shaped = copy.deepcopy(PLAN); shaped['name'] = 'Shaped test'
        for d in shaped['days']:
            for i, e in enumerate(d['ex']):
                if not e.get('hold'): e['rp'] = i >= 2  # first two exercises straight, the rest rest-pause
        ctx, page = await newpage(browser, dev=ANDROID, tag='shaped')
        await seed(page, meta={'v': 1, 'program': 'mine', 'startDate': monday(datetime.date.today()).isoformat(), 'paused': [], 'priority': [], 'restC': 150, 'restI': 75, 'restRp': 20, 'style': 'std', 'sound': True, 'effort': 'last', 'names': {}, 'lastBackup': 0, 'resetAt': 0, 'u': 1},
                   extra={'fitpitt.plan': json.dumps({'plan': shaped, 'code': plancode.encode(shaped), 'at': 1})})
        ok('the checker keeps rp true and false and marks the plan structured', await page.evaluate("P().structured === true && P().slots.A[0].rp === 0 && P().slots.A[2].rp === 1"))
        await page.click('[data-act="pickDay"][data-d="A"]')
        pv = await page.inner_text('#app .preview')
        ok('with Settings on straight sets, the coach\'s rest-pause exercises still run as rest-pause', '+ 2 mini' in pv or '+ 3 mini' in pv, pv[:300])
        await page.click('[data-act="start"]'); await page.wait_for_selector('#app .ex')
        metas = await page.evaluate("[...document.querySelectorAll('#app .ex .ex-meta')].map(x => x.innerText.replace(/\\s+/g, ' '))")
        ok('the first exercises are straight sets, the later ones one set plus mini-sets', 'mini' not in metas[0] and 'mini' not in metas[1] and 'mini' in metas[2], metas[:3])
        await page.click('[data-tab="settings"]')
        ok('Settings says the coach chose the structure and points to Change my plan', 'Your coach chose straight sets or rest-pause' in await page.inner_text('#app'))
        await ctx.close()

        # ---------- 8d2. v32: a deload week says what last time was and where to stop ----------
        ctx, page = await newpage(browser, tag='deload')
        mon = monday(datetime.date.today())
        dl_start = (mon - datetime.timedelta(days=42)).isoformat()  # week 7 of block 1 is this week: the deload
        lastwk = {'id': 'w6', 'prog': 'mine', 'day': 'A', 'date': (mon - datetime.timedelta(days=5)).isoformat(), 'startedAt': 10, 'endedAt': 11, 'dur': 3000, 'block': 1, 'week': 6, 'wib': 6, 'deload': False, 'rot': 1, 'note': '', 'u': 1,
                  'ex': [{'slot': 'A1', 'name': 'Barbell bench press', 'g': 'chest', 'lo': 6, 'hi': 10, 'bw': False, 'sets': [{'w': 135, 'r': 9, 't': 1}, {'w': 135, 'r': 8, 't': 2}, {'w': 135, 'r': 8, 't': 3}]}]}
        await seed(page, meta={'v': 1, 'program': 'mine', 'startDate': dl_start, 'paused': [], 'priority': [], 'restC': 150, 'restI': 75, 'restRp': 20, 'style': 'std', 'sound': True, 'effort': 'last', 'names': {}, 'lastBackup': 0, 'resetAt': 0, 'u': 1},
                   sessions=[lastwk], extra={'fitpitt.plan': json.dumps({'plan': PLAN, 'code': CODE, 'at': 1})})
        ok('the seventh week of the block is the deload', await page.evaluate("posFor(new Date()).deload === true"))
        await page.click('[data-act="pickDay"][data-d="A"]')
        await page.click('[data-act="start"]'); await page.wait_for_selector('#app .ex')
        dl = await page.evaluate("""() => { const x = document.querySelector('#app .ex[data-ei="0"]'); return { aim: x.querySelector('.ex-aim').innerText, rows: x.querySelectorAll('.set').length, ph: [...x.querySelectorAll('.set input[data-f="r"]')].map(i => i.placeholder), w: [...x.querySelectorAll('.set input[data-f="w"]')].map(i => i.value) }; }""")
        ok('the deload target keeps the weight, names last time and says where to stop', 'Deload. Keep 135 lb. Last time 9, 8, 8, so stop around 6, 5.' in dl['aim'], dl)
        ok('half the sets, last time\'s weight filled in, and the lower numbers in grey in the reps boxes', dl['rows'] == 2 and dl['w'] == ['135', '135'] and dl['ph'] == ['6', '5'], dl)
        nolast = await page.evaluate("""() => { const x = document.querySelector('#app .ex[data-ei="1"]'); return x.querySelector('.ex-aim').innerText; }""")
        ok('an exercise with no earlier session keeps its first-time line', 'First time' in nolast, nolast)
        await shot(page, '12b-v32-deload')
        await ctx.close()

        # ---------- 8e. v28: the week outside the gym (targets, Today card, Settings, Progress, the coach's summary, kids) ----------
        base_meta = {'v': 1, 'program': 'mine', 'startDate': monday(datetime.date.today()).isoformat(), 'paused': [], 'priority': [], 'restC': 150, 'restI': 75, 'restRp': 20, 'style': 'rp', 'sound': True, 'effort': 'last', 'names': {}, 'lastBackup': 0, 'resetAt': 0, 'u': 1}
        ctx, page = await newpage(browser, tag='week')
        await seed(page, meta=base_meta, scans=[{'id': 'sc1', 'date': (datetime.date.today() - datetime.timedelta(days=3)).isoformat(), 'weight': 200, 'fat': 15, 'u': 1}],
                   extra={'fitpitt.plan': json.dumps({'plan': PLAN, 'code': CODE, 'at': 1})})
        T = await page.evaluate('window.FP_WEEK.targets()')
        # 200 lb at 15% = 170 lb lean = 77.1 kg; BMR 370 + 21.6 × 77.1 = 2036; × 1.35 = 2748 → 2750; build +300
        ok('targets come from the latest scan with Katch-McArdle: maintenance 2,750, build 3,050 kcal, 180 g protein, 100 oz water', T['fromScan'] and T['maint'] == 2750 and T['kcal'] == 3050 and T['pro'] == 180 and T['water'] == 100 and T['steps'] == 8000 and T['sleep'] == 7.5 and T['z2'] == 90 and T['hiit'] == 1, T)
        card = page.locator('#app .wk-today')
        ok('Today has the card after the tip, with calories, protein, water, steps, sleep, zone 2, the 4×4 and morning weight', await card.count() == 1 and await card.locator('[data-wk]').count() == 7 and await card.locator('[data-act="wkHiit"]').count() == 1
           and await page.evaluate("document.querySelector('.fp-tip').nextElementSibling.classList.contains('wk-today')"))
        ct = await card.inner_text()
        ok('each row shows its target', 'target 3,050' in ct and 'target 180 g' in ct and 'target 100 oz' in ct and 'target 8,000' in ct and 'target 7.5 h' in ct and '0 of 90 min' in ct and '0 of 1.' in ct, ct)
        await shot(page, '13-v28-today')
        await page.fill('#wk-pro', '190'); await page.wait_for_timeout(700)
        await page.fill('#wk-kcal', '2900'); await page.wait_for_timeout(700)
        await page.fill('#wk-sleep', '6'); await page.wait_for_timeout(700)
        await page.fill('#wk-z2', '45'); await page.wait_for_timeout(700)
        ticks = await page.evaluate("[...document.querySelectorAll('.wk-today .wk-row')].map(r => r.querySelector('.wk-ok').classList.contains('on'))")
        ok('a tick turns on when the entry meets the target: protein 190 and 2,900 kcal (within 10%) yes, 6 h sleep and 45 of 90 zone 2 minutes no', ticks[0] and ticks[1] and not ticks[4] and not ticks[5], ticks)
        await page.click('[data-act="wkHiit"]')
        ok('the 4×4 button logs today and counts the week', 'Done today' in await card.inner_text() and await page.evaluate("window.FP_WEEK.dayOf('%s').hiit === 1" % datetime.date.today().isoformat()))
        day = await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).days.find(d => d.id === '%s')" % datetime.date.today().isoformat())
        ok('the entries are one record per date in the log', day and day['pro'] == 190 and day['kcal'] == 2900 and day['sleep'] == 6 and day['z2'] == 45 and day['hiit'] == 1 and day['u'] > 0, day)
        await page.reload(); await page.wait_for_selector('#app .wk-today')
        ok('the entries are still there after a reload', await page.input_value('#wk-pro') == '190' and 'Done today' in await page.inner_text('#app .wk-today'))
        # the Progress line and the coach's summary
        await page.click('#tabs [data-tab="progress"]')
        pl = await page.locator('#app .wk-week').inner_text()
        ok('Progress sums the week outside the gym', pl.startswith('Outside the gym:') and 'protein hit 1 of 1 days' in pl and 'sleep 6.0 h' in pl and 'zone 2 45 of 90 min' in pl and '4×4 1 of 1' in pl, pl)
        summ = await page.evaluate('window.FP_COACH.summary()')
        ok('the coach\'s summary carries the last 7 days and the targets', 'Outside the gym, last 7 days (targets: 3,050 kcal, 180 g protein' in summ and '2,900 kcal, 190 g protein, 6 h sleep, 45 min zone 2, 4x4 done' in summ and 'estimated maintenance 2,750' in summ, summ[-400:])
        # Settings: goal, activity, typed weight, and the correction from the log
        await page.click('#tabs [data-tab="settings"]')
        st = page.locator('#wk-set')
        ok('Settings has the Outside the gym card after the plan card, with the estimate', await st.count() == 1 and await page.evaluate("document.querySelector('#fp-set').nextElementSibling.id === 'wk-set'") and 'Maintenance about 2,750 kcal' in await st.inner_text() and 'from your scan' in await st.inner_text())
        await shot(page, '14-v28-settings', full=True)
        await page.click('#wk-set [data-act="wkGoal"][data-v="cut"]')
        T = await page.evaluate('window.FP_WEEK.targets()')
        ok('Cut takes 450 off maintenance and raises protein to 1 g per lb', T['kcal'] == 2300 and T['pro'] == 200 and 'Target 2,300 kcal and 200 g protein to cut' in await st.inner_text(), T)
        await page.click('#wk-set [data-act="wkAct"][data-v="active"]')
        ok('an active job raises maintenance', (await page.evaluate('window.FP_WEEK.targets()'))['maint'] == 3360)
        await page.fill('#wk-set [data-wkset="lb"]', '180'); await page.wait_for_timeout(800)
        T = await page.evaluate('window.FP_WEEK.targets()')
        ok('a typed weight overrides the scan', T['lb'] == 180 and not T['fromScan'] and T['pro'] == 180, T)
        await page.fill('#wk-set [data-wkset="lb"]', ''); await page.wait_for_timeout(800)
        await page.click('#wk-set [data-act="wkGoal"][data-v="build"]'); await page.click('#wk-set [data-act="wkAct"][data-v="desk"]')
        ok('clearing it goes back to the scan', (await page.evaluate('window.FP_WEEK.targets()'))['fromScan'])
        ok('no correction is offered before two weeks of calories and weights', await page.evaluate('window.FP_WEEK.suggest(window.FP_WEEK.targets()) === null') and 'Your log says' not in await st.inner_text())
        # 14 days of 3,000 kcal with the weight climbing 0.2 lb a day: true maintenance is about 3000 − 700 = 2300, so the app offers the −150 cap
        days = [{'id': (datetime.date.today() - datetime.timedelta(days=i)).isoformat(), 'kcal': 3000, 'wt': round(200 - 0.2 * i, 1), 'u': 1} for i in range(14)]
        await page.evaluate("ds => { const d = JSON.parse(localStorage.getItem('traininglog.v1')); d.days = ds; localStorage.setItem('traininglog.v1', JSON.stringify(d)); }", days)
        await page.reload(); await page.wait_for_selector('#app h1'); await page.click('#tabs [data-tab="settings"]')
        sg = await page.evaluate('window.FP_WEEK.suggest(window.FP_WEEK.targets())')
        ok('gaining faster than the estimate predicts lowers the offered maintenance, by at most 150', sg and sg['adj'] == -150 and sg['to'] == 2600 and sg['days'] == 14 and 'closer to 2,600 kcal' in await st.inner_text() and 'weight up 1.4 lb a week' in await st.inner_text(), (sg, (await st.inner_text())[-300:]))
        await page.click('#wk-set [data-act="wkUse"]')
        T = await page.evaluate('window.FP_WEEK.targets()')
        ok('the correction is applied only when tapped, and shows in the estimate', T['maint'] == 2600 and T['kcal'] == 2900 and 'Corrected by -150 from your log' in await st.inner_text() and (await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).meta.week.adj")) == -150, T)
        # a backup carries the days
        async with page.expect_download() as dl:
            await page.click('[data-act="exportJson"]')
        bk = json.load(open(await (await dl.value).path(), encoding='utf-8'))
        ok('a backup carries the days', len(bk['days']) == 14 and bk['days'][0]['kcal'] == 3000, len(bk.get('days', [])))
        # a kid: protein, water, sleep and steps only
        await page.evaluate("window.FP_KID = () => true")
        await page.click('#tabs [data-tab="today"]'); await page.wait_for_selector('#app .wk-today')
        kt = await page.inner_text('#app .wk-today')
        T = await page.evaluate('window.FP_WEEK.targets()')
        ok('a kid gets protein, water, sleep and steps: no calories, zone 2, 4×4 or morning weight', T['kid'] and T['kcal'] == 0 and T['pro'] == 140 and T['sleep'] == 9 and await page.locator('#app .wk-today [data-wk]').count() == 4 and 'Calories' not in kt and 'Zone 2' not in kt and '4×4' not in kt and 'weight' not in kt and 'target 9 h' in kt, (T, kt))
        await page.click('#tabs [data-tab="settings"]')
        ks = await page.inner_text('#wk-set')
        ok('a kid\'s Settings card has no goal, no calorie estimate and no cutting', 'No calorie counting' in ks and 'Cut' not in ks and 'Maintenance' not in ks and '140 g protein' in ks, ks)
        await ctx.close()

        # ---------- 9. Fixes from the review ----------
        ctx, page = await newpage(browser, tag='review')
        await page.goto(SITE); await page.wait_for_selector('#app h1')
        # a link opened in a page that already shows FitPitt
        await page.evaluate("c => { location.hash = '#plan=' + c; }", CODE)
        await page.wait_for_selector('#sheet:not([hidden]) .menu', timeout=5000)
        ok('a link opened in an open FitPitt shows the preview', (await sheet_title(page)) == "Mike's upper/lower")
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        await page.evaluate("c => { location.hash = '#plan=' + c; }", CODE)
        await page.wait_for_selector('#sheet:not([hidden]) .menu', timeout=5000)
        ok('the same link a second time works too', (await sheet_title(page)) == "Mike's upper/lower")
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        # weird input and a note above JSON
        await page.click('[data-act="fpPaste"]')
        await page.fill('#fp-text', '{"fitpitt":1,"name":{"toString":0},"days":[]}')
        await page.click('[data-act="fpCheck"]'); await page.wait_for_timeout(250)
        ok('an object where text belongs gets a reason, not a crash', 'needs a name' in await page.inner_text('#fp-err'))
        await page.fill('#fp-text', 'FP1. codes did not work on my phone, so here is the long one:\n' + PLAN_TEXT)
        await page.click('[data-act="fpCheck"]')
        await page.wait_for_selector('#sheet .menu', timeout=3000)
        ok('a note mentioning FP1. above the JSON still opens', (await sheet_title(page)) == "Mike's upper/lower")
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        # a day name without a short name: reopening the same plan recognises it, and swaps survive
        odd = {'fitpitt': 1, 'name': 'Odd days', 'days': [{'name': 'Full body workout A', 'ex': [{'name': 'Leg press', 'g': 'quad', 'sets': 3, 'reps': [8, 12]}, {'name': 'Plank', 'g': 'abs', 'sets': 2, 'reps': [30, 60], 'hold': True}]},
                                                     {'name': '+ Upper body pressing day', 'ex': [{'name': 'Push-up', 'g': 'chest', 'sets': 2, 'reps': 12, 'bw': 'true'}]}]}
        odd_code = plancode.encode(odd)
        await page.click('[data-act="fpPaste"]'); await page.fill('#fp-text', odd_code); await page.click('[data-act="fpCheck"]')
        await page.wait_for_selector('#sheet .menu')
        async with page.expect_navigation():
            await page.click('[data-act="fpUse"]')
        await page.wait_for_selector('#app .hero h1')
        await page.evaluate("() => { const d = JSON.parse(localStorage.getItem('traininglog.v1')); d.meta.names = { 'mine:1:A1': 'Hack squat' }; localStorage.setItem('traininglog.v1', JSON.stringify(d)); }")
        await page.reload(); await page.wait_for_selector('#app .hero h1')
        await page.evaluate("c => { location.hash = '#plan=' + c; }", odd_code)
        await page.wait_for_selector('#sheet:not([hidden]) .menu', timeout=5000)
        ok('reopening the plan in use is recognised', 'This is the plan this phone is on now.' in await page.inner_text('#sheet') and await page.locator('#sheet [data-act="fpUse"]').count() == 0)
        await page.click('#sheet .sheet-body [data-act="closeSheet"]')
        ok('swaps survive a reload of the same plan', await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).meta.names['mine:1:A1']") == 'Hack squat')
        ok('the swap shows on Today', 'Hack squat' in await page.inner_text('#app .preview'))
        await page.click('[data-act="pickDay"][data-d="A"]')
        ok('a hold has a fixed rest and seconds', '2 × 30–60 sec' in await page.inner_text('#app .preview'))
        # rest-pause style never turns a hold into mini-sets
        await page.evaluate("() => { const d = JSON.parse(localStorage.getItem('traininglog.v1')); d.meta.style = 'rp'; localStorage.setItem('traininglog.v1', JSON.stringify(d)); }")
        await page.reload(); await page.wait_for_selector('#app .hero h1')
        await page.click('[data-act="pickDay"][data-d="A"]')
        pv = await page.inner_text('#app .preview')
        ok('rest-pause leaves holds as straight sets', '2 × 30–60 sec' in pv and '30–60 sec + ' not in pv, pv[:300])
        # a broken backup that carries a plan does not replace the plan in use
        before = await page.evaluate("localStorage.getItem('fitpitt.plan')")
        bad_backup = os.path.join(DL, 'bad-backup.json')
        json.dump({'app': 'fitpitt', 'meta': {}, 'sessions': 'oops', 'scans': [], 'plan': {'plan': PLAN, 'code': CODE}}, open(bad_backup, 'w', encoding='utf-8'))
        await page.click('#tabs [data-tab="settings"]')
        await page.set_input_files('#importFile', bad_backup)
        await page.wait_for_timeout(500)
        ok('a broken backup is refused and the plan stays', await page.evaluate("localStorage.getItem('fitpitt.plan')") == before and 'not a backup' in await page.inner_text('#toast'))
        # a new version of a personal plan keeps the priority muscles it still trains
        await page.evaluate("() => { const d = JSON.parse(localStorage.getItem('traininglog.v1')); d.meta.priority = ['quad', 'chest']; d.meta.style = 'std'; localStorage.setItem('traininglog.v1', JSON.stringify(d)); }")
        await page.reload(); await page.wait_for_selector('#app .hero h1')
        v2 = copy.deepcopy(odd); v2['name'] = 'Odd days, version 2'; v2['days'] = [v2['days'][0]]
        await page.click('#tabs [data-tab="settings"]'); await page.click('#fp-set [data-act="fpPaste"]')
        await page.fill('#fp-text', plancode.encode(v2)); await page.click('[data-act="fpCheck"]')
        await page.wait_for_selector('#sheet .menu')
        async with page.expect_navigation():
            await page.click('[data-act="fpUse"]')
        await page.wait_for_selector('#app .hero h1')
        meta = await page.evaluate("JSON.parse(localStorage.getItem('traininglog.v1')).meta")
        ok('a new version keeps the priorities it still trains', meta['priority'] == ['quad'], meta['priority'])
        ok('a new version clears the old swaps', meta['names'] == {}, meta['names'])
        await ctx.close()

        await browser.close()

    print('\nconsole errors:', errors if errors else 'none')
    bad = [n for n, c in results if not c]
    print('\n%d checks, %d failed' % (len(results), len(bad)))
    if bad:
        print('FAILED:', bad)
        sys.exit(1)

server = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1', '--directory', str(ROOT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(0.8)
    asyncio.run(main())
finally:
    server.terminate()
    print('screenshots:', SHOTS)
