'use strict';
/* ================= Ready-made plans, written in the coach's plan format (standalone site only) =================
   Gabe, Oct 18: one app, two ways to a plan. Either the coach builds one from the intake, or the person starts on one
   of these today. These are written in exactly the format the coach writes (claude/fitpitt-plan-format.md), checked by
   the same checker (n.js) and turned into programs the same way, so warm-ups, rest-pause flags, pictures and the
   weekly-step rules behave the same whichever way a plan arrived. No `rp` here: the Settings session style decides,
   because a ready-made plan has no coach to ask. The older hand-written programs in a.js stay as they are.
   Loads after n.js and BEFORE e.js, because e.js loads the log at its end and a phone on one of these plans must find
   its program already registered (b.js normMeta drops a program key it does not know). */
(() => {
  if (typeof STANDALONE === 'undefined' || !STANDALONE || !window.FP_PLAN) return;
  const PLANS = {
    ul: {
      fitpitt: 1, name: 'Upper / lower', perWeek: 4,
      line: 'Four days a week, upper and lower twice each. About 45 minutes. The one to start on.',
      goal: 'Muscle and strength on four days a week',
      effort: 'Leave 1 or 2 reps in the tank on the early sets. Take the last set of each exercise to failure.',
      rules: [
        '**Heavy lifts first.** The first two exercises of each day are where strength shows in the log; the rest build size.',
        '**Any four days.** Upper, lower, upper, lower, with a day off between two lifting days where you can.',
      ],
      days: [
        { name: 'Upper 1', short: 'Upper 1',
          warmup: ['5 minutes easy: bike, row or a brisk walk.', 'Arm circles × 10 each way, band pull-aparts × 15, push-ups × 8.', 'Bench: two light sets, 10 reps then 5, working up to today\'s weight.'],
          ex: [
            { name: ['Barbell bench press', 'Flat DB press', 'Machine chest press'], g: 'chest', sets: 3, reps: [6, 10], rest: 'long', cue: 'Shoulder blades pulled back and down; bar to the lower chest.' },
            { name: ['Chest-supported row', 'Seated cable row', 'Single-arm DB row'], g: 'back', sets: 3, reps: [8, 12], rest: 'long', cue: 'Pull the elbows to the hips; a pause at the top.' },
            { name: ['Seated DB shoulder press', 'Machine shoulder press', 'Standing military press'], g: 'press', sets: 2, reps: [8, 12], rest: 'long', cue: 'Ribs down; press up, not forward.' },
            { name: ['Lat pulldown', 'Neutral-grip lat pulldown', 'Assisted pull-up'], g: 'back', sets: 2, reps: [10, 12], rest: 'long', cue: 'Chest up; pull the bar to the collarbone.' },
            { name: ['DB lateral raise', 'Cable lateral raise', 'Machine lateral raise'], g: 'sdelt', sets: 2, reps: [12, 20], rest: 'short', cue: 'Lead with the elbows; stop at shoulder height.' },
            { name: ['Rope pushdown', 'Overhead cable triceps extension', 'Straight-bar pushdown'], g: 'tri', sets: 2, reps: [10, 15], rest: 'short', cue: 'Elbows pinned at the sides.' },
            { name: ['Incline DB curl', 'DB curl', 'Cable curl'], g: 'bi', sets: 2, reps: [10, 15], rest: 'short', cue: 'Full stretch at the bottom, no swing.' },
          ] },
        { name: 'Lower 1', short: 'Lower 1',
          warmup: ['5 minutes easy: bike, row or a brisk walk.', 'Bodyweight squats × 10, hip hinges × 10, leg swings × 10 each side.', 'First exercise: two light sets, 10 reps then 5, working up to today\'s weight.'],
          ex: [
            { name: ['Hack squat', 'Leg press', 'High-bar back squat'], g: 'quad', sets: 3, reps: [6, 10], rest: 'long', cue: 'Whole foot on the platform; knees track over the toes.' },
            { name: ['Romanian deadlift', 'DB Romanian deadlift', 'Barbell Romanian deadlift'], g: 'ham', sets: 3, reps: [8, 12], rest: 'long', cue: 'Hips back, bar close to the legs, stop when the hamstrings pull.' },
            { name: ['Bulgarian split squat', 'Walking lunge', 'Reverse lunge'], g: 'quad', sets: 2, reps: [8, 12], rest: 'long', per: 'leg', cue: 'Long stance; front knee over the foot, torso a little forward.' },
            { name: ['Seated leg curl', 'Lying leg curl', 'Seated leg curl'], g: 'ham', sets: 2, reps: [10, 15], rest: 'short', cue: 'Slow on the way back out.' },
            { name: ['Standing calf raise', 'Leg-press calf raise', 'Single-leg calf raise'], g: 'calf', sets: 3, reps: [10, 15], rest: 'short', cue: 'Full stretch at the bottom, a pause at the top.' },
            { name: ['Cable crunch', 'Machine crunch', 'Hanging leg raise'], g: 'abs', sets: 2, reps: [10, 15], rest: 'short', cue: 'Round the back; ribs to the hips.' },
          ] },
        { name: 'Upper 2', short: 'Upper 2',
          warmup: ['5 minutes easy: bike, row or a brisk walk.', 'Arm circles × 10 each way, band pull-aparts × 15, push-ups × 8.', 'Incline press: two light sets, 10 reps then 5, working up to today\'s weight.'],
          ex: [
            { name: ['Incline DB press, 30°', 'Incline machine press', 'Incline Smith press'], g: 'chest', sets: 3, reps: [8, 12], rest: 'long', cue: 'Elbows about 45 degrees from the body.' },
            { name: ['Seated cable row', 'Single-arm DB row', 'Chest-supported row'], g: 'back', sets: 3, reps: [8, 12], rest: 'long', cue: 'Let the shoulder blades slide forward at the bottom, then pull them back.' },
            { name: ['Wide-grip lat pulldown', 'Neutral-grip lat pulldown', 'Single-arm cable pulldown'], g: 'back', sets: 2, reps: [10, 12], rest: 'long', cue: 'Elbows down and in; no leaning back.' },
            { name: ['Pec deck', 'Incline cable fly', 'Seated cable fly'], g: 'chest', sets: 2, reps: [10, 15], rest: 'short', cue: 'Slight bend in the elbows; squeeze at the middle.' },
            { name: ['Face pull', 'Reverse pec deck', 'Cable rear-delt fly'], g: 'rdelt', sets: 2, reps: [12, 20], rest: 'short', cue: 'Pull high to the face, thumbs back.' },
            { name: ['Overhead cable triceps extension', 'EZ-bar lying extension, behind the head', 'Single-arm overhead cable extension'], g: 'tri', sets: 2, reps: [10, 15], rest: 'short', cue: 'Full stretch behind the head; elbows stay still.' },
            { name: ['Cross-body hammer curl', 'Rope hammer curl', 'Preacher curl'], g: 'bi', sets: 2, reps: [10, 15], rest: 'short', cue: 'Elbows still; curl across the body.' },
          ] },
        { name: 'Lower 2', short: 'Lower 2',
          warmup: ['5 minutes easy: bike, row or a brisk walk.', 'Bodyweight squats × 10, glute bridges × 10, leg swings × 10 each side.', 'Leg press: two light sets, 10 reps then 5, working up to today\'s weight.'],
          ex: [
            { name: ['Leg press', 'Hack squat', 'Smith squat'], g: 'quad', sets: 3, reps: [8, 12], rest: 'long', cue: 'Lower until the hips start to tuck, no further.' },
            { name: ['Hip thrust', 'Machine hip thrust', 'Barbell glute bridge'], g: 'glute', sets: 3, reps: [8, 12], rest: 'long', cue: 'Chin tucked, ribs down; squeeze at the top for a second.' },
            { name: ['Leg extension', 'Single-leg leg extension', 'Leg extension'], g: 'quad', sets: 2, reps: [10, 15], rest: 'short', cue: 'Pause at the top; lower in 2 seconds.' },
            { name: ['Lying leg curl', 'Seated leg curl', 'Lying leg curl'], g: 'ham', sets: 2, reps: [10, 15], rest: 'short', cue: 'Hips stay down on the pad.' },
            { name: ['45° back extension, weighted', 'Cable pull-through', '45° back extension'], g: 'glute', sets: 2, reps: [10, 15], rest: 'short', cue: 'Hinge at the hips, flat back, squeeze the glutes to come up.' },
            { name: ['Leg-press calf raise', 'Standing calf raise', 'Single-leg calf raise, 3-second lower'], g: 'calf', sets: 3, reps: [10, 15], rest: 'short', cue: 'Full stretch at the bottom, a pause at the top.' },
            { name: ['Hanging leg raise', 'Captain\'s chair leg raise', 'Dead bug'], g: 'abs', sets: 2, reps: [10, 15], rest: 'short', cue: 'Curl the hips up, not just the legs.' },
          ] },
      ],
    },
    fb2: {
      fitpitt: 1, name: 'Two-day full body', perWeek: 2,
      line: 'Twice a week, the least that still builds. About 45 minutes. Getting back into it, or a busy stretch.',
      goal: 'Keep and build muscle on two days a week',
      effort: 'Stop each set 1 or 2 reps short of failure. The last rep should be slow but clean.',
      rules: [
        '**Two days, three apart.** Monday and Thursday, or whatever two days leave a gap. Every muscle is trained on both.',
        '**Add a third day when you can.** Just continue the rotation; the plan does not change.',
      ],
      days: [
        { name: 'Full body 1', short: 'Full body 1',
          warmup: ['5 minutes easy: bike, row or a brisk walk.', 'Bodyweight squats × 10, hip hinges × 10, arm circles × 10 each way.', 'Leg press: two light sets, 10 reps then 5, working up to today\'s weight.'],
          ex: [
            { name: ['Leg press', 'Hack squat', 'Goblet squat'], g: 'quad', sets: 3, reps: [8, 12], rest: 'long', cue: 'Whole foot on the platform; knees track over the toes.' },
            { name: ['Flat DB press', 'Barbell bench press', 'Machine chest press'], g: 'chest', sets: 3, reps: [8, 12], rest: 'long', cue: 'Shoulder blades back and down; elbows about 45 degrees from the body.' },
            { name: ['Seated cable row', 'Chest-supported row', 'Single-arm DB row'], g: 'back', sets: 3, reps: [8, 12], rest: 'long', cue: 'Pull the elbows to the hips; a pause at the top.' },
            { name: ['Romanian deadlift', 'DB Romanian deadlift', 'Kettlebell deadlift'], g: 'ham', sets: 2, reps: [8, 12], rest: 'long', cue: 'Hips back, bar close to the legs, stop when the hamstrings pull.' },
            { name: ['DB lateral raise', 'Cable lateral raise', 'Machine lateral raise'], g: 'sdelt', sets: 2, reps: [12, 20], rest: 'short', cue: 'Lead with the elbows; stop at shoulder height.' },
            { name: ['Rope pushdown', 'Straight-bar pushdown', 'Overhead cable triceps extension'], g: 'tri', sets: 2, reps: [10, 15], rest: 'short', cue: 'Elbows pinned at the sides.' },
            { name: ['Side plank', 'Pallof press hold', 'Side plank'], g: 'abs', sets: 2, reps: [30, 45], hold: true, per: 'side', cue: 'Hips high, one straight line from head to heels.' },
          ] },
        { name: 'Full body 2', short: 'Full body 2',
          warmup: ['5 minutes easy: bike, row or a brisk walk.', 'Bodyweight split squats × 8 each leg, glute bridges × 10, band pull-aparts × 15.', 'First exercise: one light set of 8 each leg before the working weight.'],
          ex: [
            { name: ['Bulgarian split squat', 'Reverse lunge', 'Step-up'], g: 'quad', sets: 3, reps: [8, 12], rest: 'long', per: 'leg', cue: 'Long stance; front knee over the foot, torso a little forward.' },
            { name: ['Lat pulldown', 'Neutral-grip lat pulldown', 'Assisted pull-up'], g: 'back', sets: 3, reps: [8, 12], rest: 'long', cue: 'Chest up; pull the bar to the collarbone.' },
            { name: ['Seated DB shoulder press', 'Machine shoulder press', 'Standing military press'], g: 'press', sets: 2, reps: [8, 12], rest: 'long', cue: 'Ribs down; press up, not forward.' },
            { name: ['Hip thrust', 'Machine hip thrust', 'Barbell glute bridge'], g: 'glute', sets: 2, reps: [8, 12], rest: 'long', cue: 'Chin tucked; squeeze at the top for a second.' },
            { name: ['Seated leg curl', 'Lying leg curl', 'Seated leg curl'], g: 'ham', sets: 2, reps: [10, 15], rest: 'short', cue: 'Slow on the way back out.' },
            { name: ['Incline DB curl', 'DB curl', 'Cable curl'], g: 'bi', sets: 2, reps: [10, 15], rest: 'short', cue: 'Full stretch at the bottom, no swing.' },
            { name: ['Standing calf raise', 'Leg-press calf raise', 'Single-leg calf raise'], g: 'calf', sets: 2, reps: [10, 15], rest: 'short', cue: 'Full stretch at the bottom, a pause at the top.' },
          ] },
      ],
    },
    home: {
      fitpitt: 1, name: 'Home dumbbells', perWeek: 3,
      line: 'Three days a week with dumbbells and a bench. No gym. About 45 minutes.',
      goal: 'Build muscle at home with dumbbells, a bench and a band',
      effort: 'Stop each set 1 or 2 reps short of failure. The last rep should be slow but clean.',
      rules: [
        '**Dumbbells, a bench and a band.** Adjustable dumbbells or a pair of heavy and a pair of light ones. An incline bench opens up the presses and rows.',
        '**When the heaviest dumbbell gets easy,** slow the lowering to 3 seconds, pause at the bottom, or move to the single-leg and single-arm versions.',
        '**Three days, a day off between.** Monday, Wednesday, Friday, or any three with a gap.',
      ],
      days: [
        { name: 'Full body 1', short: 'Full body 1',
          warmup: ['3 to 5 minutes easy: march, skip or climb stairs.', 'Bodyweight squats × 10, hip hinges × 10, arm circles × 10 each way, band pull-aparts × 15.', 'Goblet squat: one light set of 10 before the working weight.'],
          ex: [
            { name: ['Goblet squat', 'DB front squat', 'Goblet squat, 3-second lower'], g: 'quad', sets: 3, reps: [8, 12], rest: 'long', cue: 'Elbows inside the knees at the bottom; chest up.' },
            { name: ['Flat DB press', 'Incline DB press, 30°', 'DB bench press'], g: 'chest', sets: 3, reps: [8, 12], rest: 'long', cue: 'Shoulder blades back and down; elbows about 45 degrees from the body.' },
            { name: ['Single-arm DB row', 'Chest-supported row', 'Single-arm DB row'], g: 'back', sets: 3, reps: [8, 12], rest: 'long', per: 'arm', cue: 'Pull the elbow to the hip; a pause at the top.' },
            { name: ['DB Romanian deadlift', 'DB Romanian deadlift', 'Kettlebell deadlift'], g: 'ham', sets: 2, reps: [8, 12], rest: 'long', cue: 'Hips back, dumbbells close to the legs, stop when the hamstrings pull.' },
            { name: ['DB lateral raise', 'DB lateral raise', 'DB lateral raise'], g: 'sdelt', sets: 2, reps: [12, 20], rest: 'short', cue: 'Lead with the elbows; stop at shoulder height.' },
            { name: ['Dead bug', 'Side plank', 'Dead bug'], g: 'abs', sets: 2, reps: [8, 12], rest: 'short', per: 'side', cue: 'Lower back stays pressed into the floor.' },
          ] },
        { name: 'Full body 2', short: 'Full body 2',
          warmup: ['3 to 5 minutes easy: march, skip or climb stairs.', 'Bodyweight split squats × 8 each leg, glute bridges × 10, push-ups × 8.', 'First exercise: one light set of 8 each leg before the working weight.'],
          ex: [
            { name: ['Bulgarian split squat', 'Reverse lunge', 'Step-up'], g: 'quad', sets: 3, reps: [8, 12], rest: 'long', per: 'leg', cue: 'Long stance; front knee over the foot, torso a little forward.' },
            { name: ['Seated DB shoulder press', 'Half-kneeling one-arm DB press, each arm', 'Seated DB shoulder press'], g: 'press', sets: 3, reps: [8, 12], rest: 'long', cue: 'Ribs down; press up, not forward.' },
            { name: ['Chest-supported row', 'Single-arm DB row', 'Band row'], g: 'back', sets: 3, reps: [10, 15], rest: 'long', cue: 'Let the shoulder blades slide forward at the bottom, then pull them back.' },
            { name: ['Glute bridge', 'Hip thrust', 'Glute bridge'], g: 'glute', sets: 2, reps: [10, 15], rest: 'short', cue: 'Chin tucked; squeeze at the top for a second.' },
            { name: ['Push-up', 'Push-up, feet elevated', 'Push-up, 3-second lower'], g: 'chest', sets: 2, reps: [8, 15], rest: 'short', bw: true, cue: 'One straight line from head to heels; chest to the floor.' },
            { name: ['Incline DB curl', 'DB curl', 'Cross-body hammer curl'], g: 'bi', sets: 2, reps: [10, 15], rest: 'short', cue: 'Full stretch at the bottom, no swing.' },
          ] },
        { name: 'Full body 3', short: 'Full body 3',
          warmup: ['3 to 5 minutes easy: march, skip or climb stairs.', 'Bodyweight squats × 10, hip hinges × 10, band pull-aparts × 15.', 'First exercise: one light set of 10 before the working weight.'],
          ex: [
            { name: ['DB Romanian deadlift', 'Kettlebell deadlift', 'DB Romanian deadlift'], g: 'ham', sets: 3, reps: [8, 12], rest: 'long', cue: 'Hips back, dumbbells close to the legs, stop when the hamstrings pull.' },
            { name: ['Incline DB press, 30°', 'Flat DB press', 'Incline DB press, 45°'], g: 'chest', sets: 3, reps: [8, 12], rest: 'long', cue: 'Elbows about 45 degrees from the body.' },
            { name: ['Walking lunge', 'Goblet squat', 'Split squat'], g: 'quad', sets: 2, reps: [10, 15], rest: 'long', per: 'leg', cue: 'Step long; the back knee kisses the floor.' },
            { name: ['Band pull-apart', 'Band pull-apart', 'Band pull-apart'], g: 'rdelt', sets: 2, reps: [15, 20], rest: 'short', cue: 'Arms straight; squeeze the shoulder blades together.' },
            { name: ['Single-leg calf raise', 'Single-leg calf raise, 3-second lower', 'Single-leg calf raise'], g: 'calf', sets: 3, reps: [10, 15], rest: 'short', per: 'leg', cue: 'Full stretch at the bottom, a pause at the top.' },
            { name: ['DB shrug', 'DB shrug', 'DB shrug'], g: 'trap', sets: 2, reps: [10, 15], rest: 'short', cue: 'Straight up and down; hold the top for a second.' },
            { name: ['Side plank', 'Pallof press hold', 'Side plank'], g: 'abs', sets: 2, reps: [30, 45], hold: true, per: 'side', cue: 'Hips high, one straight line from head to heels.' },
          ] },
      ],
    },
  };
  // The order the pickers show, and which are for the volleyball kids (youth programs in a.js).
  const ORDER = ['ul', 'fb2', 'home', 'shape', 'build', 'vb2', 'vb1'];
  const problems = [];
  Object.keys(PLANS).forEach(k => {
    const c = window.FP_PLAN.check(PLANS[k]);
    if (!c.plan) { problems.push(k + ': ' + c.errs.join(' ')); return; }
    if (c.notes.length) problems.push(k + ': ' + c.notes.join(' '));
    const prog = window.FP_PLAN.toProgram(c.plan);
    prog.ready = true;
    PROGRAMS[k] = prog;
    VOLNOTE[k] = 'Direct sets in a build week at ' + c.plan.perWeek + ' sessions.' + (c.plan.days.length > 1 ? ' The ' + c.plan.days.length + ' days take turns.' : '');
  });
  if (problems.length) console.error('Ready-made plans: ' + problems.join(' | '));
  const order = () => ORDER.filter(k => PROGRAMS[k]).concat(Object.keys(PROGRAMS).filter(k => k !== 'mine' && !ORDER.includes(k)));
  window.FP_READY = { plans: PLANS, order, problems };
})();
