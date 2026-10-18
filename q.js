'use strict';
/* ================= Exercise pictures (standalone site only) =================
   The how-to sheet shows a rendered picture of the start and finish of an exercise (img/<key>.webp, 1024 × 632, the panel cropped out of the 1024 square,
   drawn by Grok from Gabe's template, Oct 2026) in place of the h.js sketch. Exercises with no picture yet keep the
   sketch. The keys are the ones in h.js GROUPS (window.FP_SKOF maps an exercise name to its key). Every file listed
   here must exist in img/ and be in the sw.js SHELL, so the pictures work offline; a test checks all three agree. */
(() => {
  if (typeof STANDALONE === 'undefined' || !STANDALONE) return;
  const PICS = ['abductor', 'adductor', 'back_toss', 'balance', 'bear', 'bench', 'boxjump', 'bridge', 'broad', 'bulg', 'calf', 'chest', 'cmj', 'crab',
    'crunch', 'curl', 'curl_bayes', 'curl_cable', 'curl_incline', 'curl_preacher', 'deadbug', 'dip', 'drop', 'facepull', 'fly', 'hack', 'hangraise',
    'hipthrust', 'hk_press', 'incline', 'landmine', 'lateral', 'latlunge', 'legext', 'legpress', 'linehop', 'oh_throw', 'ohp', 'ohp_seat', 'pallof',
    'pogo', 'pulldown', 'pullthrough', 'pullup', 'pushdown', 'pushup', 'rdl', 'reach', 'rfly', 'row_1a', 'row_cs', 'sa_pulldown', 'scoop', 'side_throw',
    'sideplank', 'skater', 'skull', 'slam', 'snap', 'snap1', 'squat', 'squat_bb', 'squat_box', 'stepup', 'tri_oh'];
  // One picture serves a whole movement family (h.js GROUPS), drawn for one of its names. Where the named exercise
  // uses other equipment, say what is shown and what changes (Gabe, Oct 18: "this looks like a machine on a cable
  // workout"). By name first, then by family.
  const SHOWN = { adductor: 'Shown: standing cable adduction. Same muscles as the machine, one leg at a time.',
    abductor: 'Shown: side-lying leg raise. Same muscles as the machine, one leg at a time.',
    squat: 'Shown without the weight. Goblet squat: hold one dumbbell upright against the chest, elbows inside the knees at the bottom.' };
  const SHOWN_FOR = {
    'Incline cable fly': 'Shown: pec deck. The cable fly is the same arc lying on an incline bench between two low pulleys, so the stretch comes from below.',
    'Seated cable fly': 'Shown: pec deck. The cable fly is the same arc on a bench between two pulleys set at chest height.',
    'Barbell bench press': 'Shown with dumbbells. With the bar: grip a little wider than the shoulders, bar to the lower chest, same path.',
    'Machine chest press': 'Shown with dumbbells. On the machine: seat set so the handles sit at mid-chest, same press.',
    'Incline Smith press': 'Shown with dumbbells. On the Smith machine the bar runs on rails; set the bench so the bar meets the upper chest.',
    'Incline machine press': 'Shown with dumbbells. On the machine: handles at upper-chest height, same press.',
    'Machine shoulder press': 'Shown with dumbbells. On the machine: handles level with the ears at the bottom, same press.',
    'Cable lateral raise': 'Shown with dumbbells. With the cable: stand side-on to a low pulley, the handle in the far hand, the cable crossing in front of you.',
    'Machine lateral raise': 'Shown with dumbbells. On the machine: pads against the outside of the upper arms, same arc.',
    'Reverse EZ-bar curl': 'Shown with dumbbells. With the EZ bar: palms down, same curl; the forearms do more of the work.',
    'Cross-body hammer curl': 'Shown as a plain curl. Hammer grip, thumbs up, and curl each dumbbell across to the opposite shoulder.',
    'Single-arm cable pulldown': 'Shown with the wide bar. Single-arm: one handle on a high pulley, pull the elbow to the hip, one side at a time.',
    'DB Romanian deadlift': 'Shown with a barbell. Same hinge with a dumbbell in each hand, held close to the legs.',
    'Kettlebell deadlift': 'Shown with a barbell. Same hinge with a kettlebell between the feet, from the floor.',
    'Leg-press calf raise': 'Shown standing. On the leg press: balls of the feet on the bottom edge of the platform, knees straight, same rise and stretch.',
    'Single-leg calf raise': 'Shown on two legs. One foot at a time, the other tucked behind.',
    'Single-leg calf raise, 3-second lower': 'Shown on two legs. One foot at a time, the other tucked behind, three seconds down.',
    'DB front squat': 'Shown without the weight. Front squat: a dumbbell on each shoulder, elbows high.',
    'Cable crunch': 'Shown as a floor crunch. On the cable: kneel facing a high pulley, rope behind the head, and curl the ribs to the hips.',
    'Machine crunch': 'Shown as a floor crunch. On the machine: the same curl, ribs to the hips, against the pad.',
    'Reverse pec deck': 'Shown as a band pull-apart. On the machine: chest on the pad, handles in front, sweep the arms back in the same line.',
    'Cable rear-delt fly': 'Shown as a band pull-apart. With cables crossed from chest height, same sweep.',
    'Band pull-apart': 'Shown without the band. Hold it at shoulder width in front of you and pull it to the chest.',
    'Smith squat': 'Shown with a free bar. On the Smith machine the bar runs on rails; feet a little in front of the bar.',
    'Push-up, feet elevated': 'Shown from the floor. Feet on a bench makes it harder.',
    'Push-up, hands on a bench': 'Shown from the floor. Hands on a bench makes it easier.',
  };
  window.FP_SHOWN = { SHOWN, SHOWN_FOR }; // for the tests
  const HAS = {}; PICS.forEach(k => { HAS[k] = true; });
  window.FP_PICS = PICS;
  const css = document.createElement('style');
  css.textContent = '.sk-img{display:block;width:100%;height:auto;margin:2px 0 12px;border:1px solid var(--line);border-radius:10px;background:#fff}' +
    '.sk-cap{font-size:13px;color:var(--muted);margin:-6px 0 12px}';
  document.head.appendChild(css);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const sketched = ACT.how; // g.js photos + steps, then h.js swaps in the sketch
  ACT.how = t => {
    sketched(t);
    const name = t.dataset.name || '', key = (window.FP_SKOF || {})[name]; if (!key || !HAS[key]) return;
    const body = document.querySelector('.sheet-body'), sk = body && body.querySelector('.sk'); if (!sk) return;
    const pic = '<img class="sk-img" src="img/' + key + '.webp" width="1024" height="632" alt="' + esc(name) + ', start and finish" data-key="' + key + '">' +
      (SHOWN_FOR[name] || SHOWN[key] ? '<p class="sk-cap">' + esc(SHOWN_FOR[name] || SHOWN[key]) + '</p>' : '');
    sk.insertAdjacentHTML('beforebegin', pic); sk.remove();
  };
})();
