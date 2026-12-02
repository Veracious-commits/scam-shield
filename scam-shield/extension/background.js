importScripts('api.js');

const MENU_ID = 'scamshield-check-selection';
const BADGE = {
  scam: { text: '!', color: '#b42318' },
  suspicious: { text: '?', color: '#8f5500' },
  likely_safe: { text: 'OK', color: '#17663f' },
};

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: MENU_ID,
    title: 'Check selection with Scam Shield',
    contexts: ['selection'],
  });
});

chrome.contextMenus.onClicked.addListener(async (info) => {
  if (info.menuItemId !== MENU_ID || !info.selectionText) return;
  const text = info.selectionText.trim();
  let entry;
  try {
    entry = { text, result: await checkText(text), at: Date.now() };
    const b = BADGE[entry.result.verdict];
    await chrome.action.setBadgeBackgroundColor({ color: b.color });
    await chrome.action.setBadgeText({ text: b.text });
  } catch (err) {
    entry = { text, error: err.message, at: Date.now() };
    await chrome.action.setBadgeBackgroundColor({ color: '#4a5764' });
    await chrome.action.setBadgeText({ text: '…' });
  }
  // Session storage is cleared when the browser closes, so checked text is not kept on disk.
  await chrome.storage.session.set({ last: entry });
  try {
    await chrome.action.openPopup(); // not available in every Chrome version; the badge is the fallback
  } catch (_) { /* ignore */ }
});
