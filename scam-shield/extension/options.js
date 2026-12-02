(async () => {
  const input = document.getElementById('base');
  const out = document.getElementById('msg');
  input.value = await getApiBase();

  document.getElementById('save').addEventListener('click', async () => {
    let url;
    try {
      url = new URL(input.value.trim());
      if (!['http:', 'https:'].includes(url.protocol)) throw new Error('protocol');
    } catch (_) {
      out.textContent = 'Enter a full address such as https://scam.example.com';
      return;
    }
    const origin = `${url.origin}/*`;
    const already = await chrome.permissions.contains({ origins: [origin] });
    if (!already) {
      const granted = await chrome.permissions.request({ origins: [origin] });
      if (!granted) { out.textContent = 'Permission was not granted, so the address was not saved.'; return; }
    }
    await chrome.storage.sync.set({ apiBase: url.origin });
    out.textContent = 'Saved.';
  });
})();
