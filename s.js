'use strict';
/* ================= Tick first, type later (standalone site only) =================
   Gabe, Oct 12: a set ends when the weight goes down, and the clock should start right then, not after the reps are
   typed. Two things here:
   1. The tick restarts the stopwatch (k.js) from zero, every time a set is logged, so the stopwatch reads "time since
      the last set" without a second tap. It turns red once the exercise's rest (the number shown beside the sets) is
      up. The stopwatch's own controls still work.
   2. The tick logs the set even with the reps box blank; the box stays marked while you rest, and the reps go in when
      you have your breath. A set still blank when the workout is finished is saved with the reps the app expected
      (last time's reps, or the bottom of the range) and flagged `a` (assumed), and the target rules then ask you to
      beat last time instead of adding weight off a number nobody typed.
   3. (Gabe, Oct 18, v30) One tone when the rest is up, whatever the rest (20 s between mini-sets, 2 minutes on a heavy
      lift): the cue for the next set. The stopwatch keeps running. The tone uses the base app's sound setting
      (S.meta.sound, on by default), which k.js had hidden with the old rest timer; a "Rest tone" switch brings it back
      in Settings. On an iPhone the tone follows the silent switch and there is no vibration. */
(() => {
  if (typeof STANDALONE === 'undefined' || !STANDALONE) return;
  const css = document.createElement('style');
  css.textContent = '.set.done .field input.want{border-color:var(--day);background:var(--surface);box-shadow:inset 0 0 0 1px var(--day)}' +
    '.sw.on.late{color:var(--alert)}';
  document.head.appendChild(css);
  let toldOnce = null; // one hint per workout
  let restDue = 0; // when the current rest is up, ms since epoch; 0 = no set logged yet
  let toned = false; // the tone for the current rest has played

  // The stopwatch starts over from zero whenever a set is logged.
  function restart(sec) {
    if (ACT.swRestart) ACT.swRestart();
    restDue = sec > 0 ? Date.now() + sec * 1000 : 0; toned = false;
    late();
  }
  function late() {
    const el = document.getElementById('sw'), isLate = !!restDue && !!S.active && Date.now() > restDue;
    if (el) el.classList.toggle('late', isLate);
    if (isLate && !toned) { toned = true; tone(); }
  }
  setInterval(late, 1000);
  // One tone, about half a second, and a short buzz where the phone has one. AC is the base app's audio context (e.js),
  // primed by the tick itself, since browsers only let a tap start audio.
  function tone() {
    if (window.FP_ON_TONE) window.FP_ON_TONE(); // the tests listen here
    if (!S.meta.sound) return;
    try { if (navigator.vibrate) navigator.vibrate(220); } catch (e) { /* ignore */ }
    try {
      if (typeof AC === 'undefined' || !AC) return;
      const t = AC.currentTime, o = AC.createOscillator(), g = AC.createGain();
      o.type = 'sine'; o.frequency.value = 880; o.connect(g); g.connect(AC.destination);
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.3, t + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.5);
      o.start(t); o.stop(t + 0.55);
    } catch (e) { /* no audio here */ }
  }

  const tick = ACT.toggleSet;
  ACT.toggleSet = t => {
    const a = S.active; if (!a) return tick(t);
    const { ei, si } = rowOf(t), e = a.ex[ei], s = e.sets[si];
    if (s.done) return tick(t); // undo
    if (s.r > 0) { tick(t); if (s.done) restart(restOf(e)); return; } // a normal tick with the reps typed
    if (s.w == null) s.w = 0;
    resumeClock(a); primeAudio();
    s.done = true; s.t = Date.now(); s.r = null;
    if (trimLeadIn(a)) toast('Clock restarted from your first set.');
    saveActive(true); render();
    restart(restOf(e));
    if (toldOnce !== a.id) { toldOnce = a.id; toast('Logged. Type the reps when you have your breath.'); }
  };

  // Mark the reps box of a logged set that is still blank.
  function mark() {
    document.querySelectorAll('.set.done input[data-f="r"]').forEach(inp => { inp.classList.toggle('want', !(num(inp.value) > 0)); });
  }
  new MutationObserver(mark).observe($('#app'), { childList: true, subtree: true });
  document.addEventListener('input', e => { if (e.target.matches && e.target.matches('.set.done input[data-f="r"]')) mark(); });

  // Finishing: fill the blanks with what the app expected and flag them.
  const realFinish = finishWorkout;
  finishWorkout = function () {
    const a = S.active; if (!a) return realFinish();
    const flagged = [];
    a.ex.forEach((e, ei) => {
      let n = 0;
      e.sets.forEach((s, si) => {
        if (!s.drop) n++;
        if (!s.done || s.r > 0) return;
        const ph = !s.drop && e.ph && e.ph[n - 1] ? +e.ph[n - 1] : 0;
        s.r = ph > 0 ? ph : Math.max(1, e.lo || 1); flagged.push([ei, si]);
      });
    });
    const id = a.id;
    realFinish(); restDue = 0;
    if (!flagged.length || S.active) return; // nothing assumed, or the finish was refused
    const sess = S.sessions.find(x => x.id === id); if (!sess) return;
    // The saved session keeps only done sets, in order; map each flagged set to its place among them.
    const pos = {}; a.ex.forEach((e, ei) => { let k = 0; e.sets.forEach((s, si) => { if (s.done) { pos[ei + ':' + si] = k++; } }); });
    const bySlot = {}; sess.ex.forEach(x => { bySlot[x.slot] = x; });
    flagged.forEach(([ei, si]) => { const x = bySlot[a.ex[ei].slot], k = pos[ei + ':' + si]; if (x && x.sets[k]) x.sets[k].a = true; });
    saveSession(sess);
    toast(flagged.length + (flagged.length === 1 ? ' set was saved with assumed reps.' : ' sets were saved with assumed reps.'));
  };

  // Settings: the rest tone switch (the base app's sound setting, which k.js hides with the old rest timer).
  function toneSetting() {
    if (tab !== 'settings' || !S.meta.program || document.getElementById('restTone')) return;
    const all = Array.from(app.querySelectorAll('.setting')), at = all.find(x => /Session style/.test(x.textContent)) || all[all.length - 1]; if (!at) return;
    const el = document.createElement('div'); el.className = 'setting';
    el.innerHTML = '<span class="s-l">Rest tone</span><p>One tone when the rest between sets is up, whether that is 20 seconds between mini-sets or 2 minutes on a heavy lift. The stopwatch keeps running. On an iPhone the tone follows the silent switch.</p>' +
      '<div class="tickrow" style="margin-top:6px"><label><input type="checkbox" id="restTone"' + (S.meta.sound ? ' checked' : '') + '> Tone when the rest is up</label></div>';
    at.after(el);
  }
  document.addEventListener('change', e => { if (e.target && e.target.id === 'restTone') { S.meta.sound = e.target.checked; saveMeta(); if (e.target.checked) { primeAudio(); setTimeout(tone, 150); } } });
  new MutationObserver(toneSetting).observe($('#app'), { childList: true });
  toneSetting();
  window.FP_REST = { due: () => restDue, set: ms => { restDue = ms; toned = false; } }; // for the tests

  // Targets: a session with assumed reps never earns a weight step on its own.
  const prev = aim;
  aim = function (p, deload) {
    const out = prev(p, deload);
    if (deload || (p.t && p.t !== 'str')) return out;
    const last = lastFor(p.name, false); if (!last) return out;
    const m = last.e.sets.filter(x => !x.drop), w = m[0] ? m[0].w || 0 : 0;
    const steps = (out.ws.length && out.ws[0] > w) || /Add weight|goes to|next small step|went past/.test(out.text || '');
    if (!m.some(x => x.a) || !steps) return out;
    const n = m.filter(x => x.a).length;
    return { text: 'Stay at ' + fmtLoad(w, p.bw) + ' and beat ' + m.map(x => x.r).join(', ') + '. Last time the reps on ' + (n === 1 ? 'one set were' : n + ' sets were') + ' assumed, not typed, so no weight goes on until a full set of real numbers.', ws: m.map(() => w), reps: m.map(x => x.r) };
  };

  // Deload week: say what last time was and where to stop (Gabe, Dec 5 2026, v32). The base app shows only "stop 3 or 4
  // reps short" and blanks the grey numbers in the reps boxes, which read as "the app has stopped updating": he added
  // reps instead of backing off. Now the target does the arithmetic and the boxes carry the lower numbers.
  const eased = aim;
  aim = function (p, deload) {
    const out = eased(p, deload);
    if (!deload || (p.t && p.t !== 'str') || P().youth) return out;
    const last = lastFor(p.name, false); if (!last) return out; // only a real (non-deload) session counts as last time
    const m = last.e.sets.filter(x => !x.drop && x.r > 0); if (!m.length) return out;
    const w = m[0].w || 0, was = m.map(x => x.r), n = Math.max(1, p.sets || 1);
    const stop = Array.from({ length: n }, (_, i) => Math.max(1, (was[i] != null ? was[i] : was[was.length - 1]) - 3));
    return { text: 'Deload. Keep ' + fmtLoad(w, p.bw) + '. Last time ' + was.join(', ') + ', so stop around ' + stop.join(', ') + '.', ws: out.ws, reps: stop };
  };
})();
