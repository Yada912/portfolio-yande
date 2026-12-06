import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'file:///D:/Portfolio_2026_Build/_work/shooter/node_modules/puppeteer-core/lib/esm/puppeteer/puppeteer-core.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const BOOK_DIR = path.resolve(__dirname, '..');
const PROC_DIR = path.join(BOOK_DIR, 'processed_assets');
const PRINT_HTML = path.join(PROC_DIR, 'index.print.html');

if (!fs.existsSync(PRINT_HTML)) {
  console.error('Missing processed_assets/index.print.html. Run prepare-print-assets.py first.');
  process.exit(1);
}

const fileUrl = 'file:///' + PRINT_HTML.replace(/\\/g, '/');

const browser = await puppeteer.launch({
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: 'new',
  args: ['--allow-file-access-from-files'],
});

async function renderVariant(query, outName) {
  const page = await browser.newPage();
  const errors = [];
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push('console: ' + m.text());
  });
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));

  await page.goto(fileUrl + query, { waitUntil: 'networkidle0' });
  await page.emulateMediaType('print');
  await page.evaluate(() => document.fonts.ready);

  const check = await page.evaluate(() => {
    const fonts = [...new Set([...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family))];
    const imgs = [...document.querySelectorAll('img')];
    const brokenImgs = imgs.filter((i) => !i.complete || i.naturalWidth === 0).map((i) => i.getAttribute('src'));
    const liveIssues = [...document.querySelectorAll('section.page')].map((p) => {
      const live = p.querySelector('.page-live');
      const body = p.querySelector('.page-body');
      return {
        page: p.dataset.page,
        liveH: live.scrollWidth - live.clientWidth,
        liveV: live.scrollHeight - live.clientHeight,
        bodyH: body ? body.scrollWidth - body.clientWidth : 0,
        bodyV: body ? body.scrollHeight - body.clientHeight : 0,
      };
    }).filter((x) => x.liveH > 2 || x.liveV > 2 || x.bodyH > 2 || x.bodyV > 2);
    return { fonts, imgCount: imgs.length, brokenImgs, liveIssues };
  });

  if (errors.length || check.brokenImgs.length || check.liveIssues.length) {
    console.error(`Render check failed for ${outName}:`, { errors, check });
    await browser.close();
    process.exit(1);
  }

  const outPath = path.join(PROC_DIR, outName);
  await page.pdf({
    path: outPath,
    printBackground: true,
    preferCSSPageSize: true,
  });

  const sizeMb = (fs.statSync(outPath).size / 1048576).toFixed(2);
  console.log(`[OK] Rendered ${outName} (${sizeMb} MB) | Fonts: ${check.fonts.join(', ')} | Imgs: ${check.imgCount} | LiveIssues: 0`);
  await page.close();
}

await renderVariant('?bleed=1', 'raw_print_bleed.pdf');
await renderVariant('?mode=spread', 'raw_trim_single.pdf');
await browser.close();
