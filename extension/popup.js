(async () => {
  const $ = (id) => document.getElementById(id);
  const msg = $('msg');
  const btn = $('check');
  const FRESH_MS = 2 * 60 * 1000; // only reuse a context-menu result if it just happened

  function showError(text) {
    $('error').textContent = text || '';
    $('error').hidden = !text;
  }

  function show(result) {
    const section = $('result');
    section.dataset.level = result.verdict;
    $('title').textContent = VERDICT_TEXT[result.verdict];
    const pct = Math.round(result.scam_probability * 100);
    $('fill').style.width = `${Math.max(2, pct)}%`;
    $('pct').textContent = `${pct}% estimated scam likelihood`;
    $('reasons').replaceChildren(...result.reasons.map((r) => {
      const li = document.createElement('li');
      li.textContent = r;
      return li;
    }));
    section.hidden = false;
    $('title').focus();
  }

  async function run() {
    const text = msg.value.trim();
    if (!text) { showError('Paste a message first.'); msg.focus(); return; }
    showError('');
    btn.disabled = true;
    try {
      show(await checkText(text));
    } catch (err) {
      $('result').hidden = true;
      showError(err.message);
    } finally {
      btn.disabled = false;
    }
  }

  $('open-web').href = await getApiBase();
  btn.addEventListener('click', run);
  msg.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); run(); }
  });

  // If the user just used the right-click menu, show that result.
  const { last } = await chrome.storage.session.get('last');
  if (last && Date.now() - last.at < FRESH_MS) {
    msg.value = last.text;
    if (last.error) showError(last.error); else show(last.result);
  }
  await chrome.action.setBadgeText({ text: '' });
})();
