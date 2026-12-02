// Browser smoke test for the web UI. Needs a running server and puppeteer:
//   npm i puppeteer && node scripts/ui_smoke.mjs            (BASE_URL defaults to http://localhost:8000)
// With puppeteer-core, set CHROME_PATH to a Chrome/Chromium binary.
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let puppeteer; try { puppeteer = require('puppeteer'); } catch { puppeteer = require('puppeteer-core'); }

const base = process.env.BASE_URL || 'http://localhost:8000';
const browser = await puppeteer.launch({ headless: 'shell', executablePath: process.env.CHROME_PATH, args: ['--no-sandbox'] });
const page = await browser.newPage();
const problems = [];
page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) problems.push(`${m.type()}: ${m.text()}`); });
page.on('pageerror', (e) => problems.push(`pageerror: ${e.message}`));
const check = (cond, msg) => { if (!cond) problems.push(`FAILED: ${msg}`); };

await page.goto(base, { waitUntil: 'networkidle0' });
await page.click('[data-sample="cashback"]');
await page.waitForSelector('#result:not([hidden])');
check((await page.$eval('#verdict-title', (e) => e.textContent)).includes('scam'), 'cashback sample is called a scam');
check((await page.$$('#bubble-text mark')).length > 0, 'suspicious phrases are marked');
check((await page.$$('#reasons li')).length > 0, 'reasons are listed');

await page.click('[data-sample="otp"]');
await page.waitForFunction(() => document.getElementById('verdict-title').textContent.includes('No scam signs'));
check((await page.$$('#bubble-text mark')).length === 0, 'genuine OTP message has no marks');

await page.click('#clear');
await page.click('#check');
check(await page.$eval('#field-error', (e) => !e.hidden), 'empty submit shows an error');

// XSS guard: user text must never be interpreted as HTML
await page.type('#msg', '<img src=x onerror=window.__pwned=1> share your OTP now');
await page.click('#check');
await page.waitForSelector('#result:not([hidden])');
check(!(await page.evaluate(() => window.__pwned)), 'HTML in a message is not executed');
check((await page.$$('#bubble-text img')).length === 0, 'HTML in a message is rendered as text');

await browser.close();
console.log(problems.length ? `PROBLEMS:\n${problems.join('\n')}` : 'UI smoke test passed');
process.exit(problems.length ? 1 : 0);
