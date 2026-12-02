/* Scam Shield UI. No frameworks, no build step. All user text goes in via textContent, never innerHTML. */
(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const els = {
    msg: $('msg'), count: $('count'), check: $('check'), clear: $('clear'),
    fieldError: $('field-error'), status: $('status'), netError: $('net-error'),
    empty: $('empty'), result: $('result'), verdict: $('verdict'),
    title: $('verdict-title'), sub: $('verdict-sub'), type: $('verdict-type'),
    meter: $('meter'), pct: $('pct'), modeNote: $('mode-note'),
    bubble: $('bubble-text'), bubbleTitle: $('bubble-title'), reasons: $('reasons'), noReasons: $('no-reasons'),
    actions: $('actions'), feedback: $('feedback'), consent: $('consent'), thanks: $('fb-thanks'),
  };

  const SAMPLES = {
    cashback: 'Congratulations! Cashback of Rs 499 is waiting. Approve the collect request on your UPI app and enter your PIN to receive it.',
    kyc: 'Dear customer, your SBI account will be blocked today. Update your KYC immediately at sbi-kyc-update.xyz/login',
    job: 'Part-time job! Earn Rs 5,000 daily by liking YouTube videos. No experience needed. Message on WhatsApp +91 9876501234',
    otp: '482913 is your OTP for login to HDFC Bank. Do not share it with anyone. HDFC Bank never asks for your OTP.',
  };

  const TYPE_LABEL = {
    digital_arrest: 'a "digital arrest" scam',
    fake_kyc: 'a fake KYC or bank-alert scam',
    upi_collect: 'a UPI collect-request scam',
    job_task: 'a task or job scam',
    courier: 'a parcel or courier-fee scam',
    investment: 'an investment scam',
    other_scam: 'a prize, loan, fine or refund scam',
  };

  const RISKY_STEPS = [
    "Don't open links, call numbers in the message, or share OTPs, PINs or card details.",
    "Don't send money, even a small \"fee\" or \"deposit\".",
    "Check using your bank's official app, or the number printed on your card, never the one in the message.",
    'Block the sender and delete the message.',
  ];

  const VERDICTS = {
    scam: {
      title: 'Very likely a scam',
      sub: "Don't click, reply or pay.",
      steps: RISKY_STEPS,
    },
    suspicious: {
      title: 'Suspicious',
      sub: 'Treat it as unsafe until you have checked another way.',
      steps: RISKY_STEPS,
    },
    likely_safe: {
      title: 'No scam signs found',
      sub: "That isn't a guarantee, so stay careful with anything that asks for money.",
      steps: [
        'If it asks for money, a code, a PIN, Aadhaar or PAN, confirm through the official app or website first.',
        'Never share an OTP with anyone, even someone who says they work for your bank.',
        'If something still feels wrong, trust that and check with the sender in person or by a number you already know.',
      ],
    },
  };

  let last = null; // { verdict, probability, text } of the most recent result

  /* ---------- helpers ---------- */

  const reduceMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function show(el, on) { el.hidden = !on; }

  function setError(message) {
    els.fieldError.textContent = message || '';
    show(els.fieldError, !!message);
    els.msg.setAttribute('aria-invalid', message ? 'true' : 'false');
  }

  function setNetError(message) {
    els.netError.textContent = message || '';
    show(els.netError, !!message);
  }

  /** Split text into runs, each tagged with the findings (by index) that cover it. */
  function segments(text, findings) {
    const cuts = new Set([0, text.length]);
    findings.forEach((f) => f.spans.forEach(([a, b]) => {
      cuts.add(Math.max(0, Math.min(a, text.length)));
      cuts.add(Math.max(0, Math.min(b, text.length)));
    }));
    const points = [...cuts].sort((x, y) => x - y);
    const runs = [];
    for (let k = 0; k < points.length - 1; k += 1) {
      const start = points[k];
      const end = points[k + 1];
      if (start === end) continue;
      const cover = [];
      findings.forEach((f, i) => {
        if (f.spans.some(([a, b]) => a <= start && end <= b)) cover.push(i);
      });
      const prev = runs[runs.length - 1];
      if (prev && prev.cover.join() === cover.join()) prev.end = end; // merge identical neighbours
      else runs.push({ start, end, cover });
    }
    return runs;
  }

  function renderBubble(text, findings) {
    els.bubble.replaceChildren();
    let markIndex = 0;
    // Footnote number goes once per finding, after the last place it is marked.
    const lastEnd = findings.map((f) => Math.max(...f.spans.map(([, b]) => b)));
    segments(text, findings).forEach((run) => {
      const piece = text.slice(run.start, run.end);
      if (run.cover.length === 0) {
        els.bubble.append(document.createTextNode(piece));
        return;
      }
      const mark = document.createElement('mark');
      mark.dataset.i = String(Math.min(markIndex, 7));
      markIndex += 1;
      mark.append(document.createTextNode(piece));
      run.cover.forEach((i) => {
        if (lastEnd[i] === run.end) {
          const sup = document.createElement('sup');
          sup.textContent = String(i + 1);
          mark.append(sup);
        }
      });
      els.bubble.append(mark);
    });
  }

  function phrases(text, finding) {
    const seen = [];
    finding.spans.forEach(([a, b]) => {
      const p = text.slice(a, b).trim();
      if (p && !seen.includes(p) && p.length <= 60) seen.push(p);
    });
    return seen.slice(0, 4);
  }

  function renderReasons(result) {
    els.reasons.replaceChildren();
    result.findings.forEach((f, i) => {
      const li = document.createElement('li');
      const fn = document.createElement('span');
      fn.className = 'fn';
      fn.textContent = String(i + 1);
      fn.setAttribute('aria-hidden', 'true');
      const body = document.createElement('div');
      const why = document.createElement('p');
      why.className = 'why';
      why.textContent = f.reason;
      body.append(why);
      const quoted = phrases(result.text, f);
      if (quoted.length) {
        const q = document.createElement('p');
        q.className = 'quote';
        q.textContent = `Marked: ${quoted.map((p) => `\u201C${p}\u201D`).join(', ')}`;
        body.append(q);
      }
      li.append(fn, body);
      els.reasons.append(li);
    });

    const none = result.findings.length === 0;
    show(els.noReasons, none);
    if (none) {
      els.noReasons.textContent = result.verdict === 'likely_safe'
        ? 'None of the known scam patterns were found in this message.'
        : 'No single phrase stands out. The model flagged the overall wording, so be careful with this message.';
    }
  }

  function renderResult(result) {
    last = { verdict: result.verdict, probability: result.scam_probability, text: result.text };
    const v = VERDICTS[result.verdict];

    els.verdict.dataset.level = result.verdict;
    els.title.textContent = v.title;
    els.sub.textContent = v.sub;

    const typeName = TYPE_LABEL[result.scam_type];
    show(els.type, !!typeName && result.verdict !== 'likely_safe');
    if (typeName) els.type.textContent = `Closest match: ${typeName}. This is a best guess.`;

    const pct = Math.round(result.scam_probability * 100);
    els.pct.textContent = `${pct}%`;
    els.meter.dataset.level = result.verdict;
    els.meter.style.setProperty('--p', String(Math.max(0.02, result.scam_probability)));
    els.meter.setAttribute(
      'aria-label',
      `Estimated scam likelihood ${pct} percent. Warning above 50, scam above 80.`,
    );
    els.modeNote.textContent = result.mode === 'rules_only'
      ? 'The model is not loaded, so this uses pattern rules only.'
      : 'From a model trained mostly on synthetic examples.';

    renderBubble(result.text, result.findings);
    els.bubbleTitle.textContent = result.findings.length ? 'The message, marked' : 'The message';
    renderReasons(result);

    els.actions.replaceChildren(...v.steps.map((s) => {
      const li = document.createElement('li');
      li.textContent = s;
      return li;
    }));

    // Reset feedback for this result
    els.thanks.textContent = '';
    show(els.thanks, false);
    els.consent.checked = false;
    els.feedback.querySelectorAll('button').forEach((b) => { b.disabled = false; });

    show(els.empty, false);
    show(els.result, true);
    els.result.classList.remove('is-in');
    void els.result.offsetWidth; // restart the marker and meter animations
    requestAnimationFrame(() => els.result.classList.add('is-in'));

    els.title.focus({ preventScroll: true });
    els.result.scrollIntoView({ behavior: reduceMotion() ? 'auto' : 'smooth', block: 'nearest' });
  }

  /* ---------- actions ---------- */

  async function checkMessage() {
    const text = els.msg.value.trim();
    setNetError('');
    if (!text) {
      setError('Paste a message first.');
      els.msg.focus();
      return;
    }
    setError('');

    els.check.disabled = true;
    show(els.result, false);
    show(els.empty, false);
    show(els.status, true);

    try {
      const res = await fetch('/predict', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      });
      if (res.status === 429) {
        const wait = res.headers.get('Retry-After') || '30';
        throw new Error(`You're checking messages very quickly. Try again in ${wait} seconds.`);
      }
      if (res.status === 422) {
        throw new Error("That message couldn't be checked. Make sure it isn't empty or longer than 2,000 characters.");
      }
      if (!res.ok) throw new Error('Something went wrong on the server. Try again in a moment.');
      renderResult(await res.json());
    } catch (err) {
      show(els.empty, true);
      setNetError(err instanceof TypeError
        ? "Can't reach the Scam Shield server. Check that it is running, then try again."
        : err.message);
    } finally {
      show(els.status, false);
      els.check.disabled = false;
    }
  }

  async function sendFeedback(label) {
    if (!last) return;
    const consent = els.consent.checked;
    els.feedback.querySelectorAll('button').forEach((b) => { b.disabled = true; });
    try {
      const res = await fetch('/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          predicted_verdict: last.verdict,
          predicted_probability: last.probability,
          user_label: label,
          text: consent ? last.text : null,
          consent_to_store_text: consent,
        }),
      });
      if (!res.ok) throw new Error('feedback failed');
      const body = await res.json();
      els.thanks.textContent = body.stored_text
        ? 'Thanks. Your message was saved to help improve detection.'
        : 'Thanks. Your answer was noted and the message was not kept.';
    } catch (_) {
      els.thanks.textContent = "Your feedback didn't go through. Please try again.";
      els.feedback.querySelectorAll('button').forEach((b) => { b.disabled = false; });
    }
    show(els.thanks, true);
  }

  /* ---------- wiring ---------- */

  els.msg.addEventListener('input', () => {
    els.count.textContent = String(els.msg.value.length);
    if (els.msg.value.trim()) setError('');
  });
  els.msg.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); checkMessage(); }
  });
  els.check.addEventListener('click', checkMessage);
  els.clear.addEventListener('click', () => {
    els.msg.value = '';
    els.count.textContent = '0';
    setError('');
    setNetError('');
    show(els.result, false);
    show(els.empty, true);
    els.msg.focus();
  });
  document.querySelectorAll('[data-sample]').forEach((btn) => {
    btn.addEventListener('click', () => {
      els.msg.value = SAMPLES[btn.dataset.sample];
      els.count.textContent = String(els.msg.value.length);
      checkMessage();
    });
  });
  els.feedback.querySelectorAll('[data-label]').forEach((btn) => {
    btn.addEventListener('click', () => sendFeedback(btn.dataset.label));
  });

  // Exposed only so the offline DOM test can exercise the pure helper.
  window.__scamShield = { segments };
})();
