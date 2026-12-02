/* Shared by the service worker, popup and options page. Plain script, no modules. */
const DEFAULT_API_BASE = 'http://localhost:8000';

async function getApiBase() {
  const { apiBase } = await chrome.storage.sync.get({ apiBase: DEFAULT_API_BASE });
  return apiBase.replace(/\/+$/, '');
}

/** Returns the /predict JSON, or throws an Error with a message that is safe to show the user. */
async function checkText(text) {
  const base = await getApiBase();
  let res;
  try {
    res = await fetch(`${base}/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: text.slice(0, 2000) }),
    });
  } catch (_) {
    throw new Error(`Can't reach ${base}. Is the Scam Shield server running? You can change the address in the extension options.`);
  }
  if (res.status === 429) throw new Error('Too many checks in a short time. Wait a moment and try again.');
  if (!res.ok) throw new Error(`The server returned an error (${res.status}).`);
  return res.json();
}

const VERDICT_TEXT = {
  scam: 'Very likely a scam',
  suspicious: 'Suspicious',
  likely_safe: 'No scam signs found',
};
