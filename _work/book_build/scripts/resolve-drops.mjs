import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const BOOK_DIR = path.resolve(__dirname, '..');
const ROOT_DIR = path.resolve(BOOK_DIR, '..', '..');

const MANUAL_DROP_DIR = path.join(ROOT_DIR, '02_manual_drop_required');
const CONTACT_SHEETS_DIR = path.join(ROOT_DIR, '03_optimized_assets', 'contact_sheets');
const HTML_PATH = path.join(BOOK_DIR, 'index.html');
const TOKENS_PATH = path.join(BOOK_DIR, 'styles', 'tokens.css');
const MANIFEST_PATH = path.join(BOOK_DIR, 'assets-manifest.json');

const DROP_FOLDERS = [
  'headshot',
  'selected_photos_12_to_16',
  'curhatorium_best',
  'dies_natalis_extras',
  'extra_screens_if_needed',
];

function parseCsvLine(line) {
  const out = [];
  let cur = '';
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i++;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === ',' && !inQuotes) {
      out.push(cur);
      cur = '';
    } else {
      cur += ch;
    }
  }
  out.push(cur);
  return out;
}

function loadContactSheetIndex() {
  const index = new Map();
  if (!fs.existsSync(CONTACT_SHEETS_DIR)) return index;

  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.isFile() && entry.name.endsWith('_index.csv')) {
        const lines = fs.readFileSync(full, 'utf8').split(/\r?\n/).filter(Boolean);
        if (lines.length < 2) continue;
        const headers = parseCsvLine(lines[0]);
        const numIdx = headers.indexOf('number');
        const fileIdx = headers.indexOf('file');
        const pathIdx = headers.indexOf('path');
        for (let i = 1; i < lines.length; i++) {
          const cols = parseCsvLine(lines[i]);
          const num = (cols[numIdx] || '').trim();
          if (num) {
            index.set(num.toUpperCase(), {
              number: num,
              file: (cols[fileIdx] || '').trim(),
              path: (cols[pathIdx] || '').trim(),
              csv: path.relative(ROOT_DIR, full),
            });
          }
        }
      }
    }
  };
  walk(CONTACT_SHEETS_DIR);
  return index;
}

function inspectManualDrops(sheetIndex) {
  console.log('=== 1. MANUAL DROP AUDIT (02_manual_drop_required) ===');
  const results = {};
  for (const folder of DROP_FOLDERS) {
    const dir = path.join(MANUAL_DROP_DIR, folder);
    if (!fs.existsSync(dir)) {
      console.log(`- ${folder}/: [MISSING FOLDER]`);
      results[folder] = { files: [], picks: [], missing: true };
      continue;
    }
    const entries = fs.readdirSync(dir, { withFileTypes: true })
      .filter((e) => e.isFile() && e.name.toLowerCase() !== 'readme.txt');
    const dataFiles = entries.filter((e) => e.name.toLowerCase() !== 'picks.txt').map((e) => e.name);
    const picksFile = entries.find((e) => e.name.toLowerCase() === 'picks.txt');
    const resolvedPicks = [];

    if (picksFile) {
      const lines = fs.readFileSync(path.join(dir, picksFile.name), 'utf8')
        .split(/\r?\n/)
        .map((l) => l.trim())
        .filter((l) => l && !l.startsWith('#'));
      for (const line of lines) {
        const [rawId, ...rest] = line.split(/\s+/);
        const id = rawId.toUpperCase();
        const match = sheetIndex.get(id);
        resolvedPicks.push({
          id,
          caption: rest.join(' '),
          resolved: match || null,
        });
      }
    }

    const status = dataFiles.length === 0 && resolvedPicks.length === 0
      ? (folder === 'selected_photos_12_to_16' ? 'EMPTY (BLOCKS p. 14)' : 'EMPTY (using OPEN_ITEMS default)')
      : `${dataFiles.length} file(s), ${resolvedPicks.length} pick(s)`;
    console.log(`- ${folder}/: ${status}`);
    for (const pick of resolvedPicks) {
      if (!pick.resolved) {
        console.warn(`  [WARN] Unresolved pick ID: ${pick.id}`);
      } else {
        console.log(`  -> ${pick.id} => ${pick.resolved.file}`);
        if (/^(PH-SICHH|PH-SICGL)-/.test(pick.id)) {
          console.warn(`  [WARN] ${pick.id} is from Kamera Wira — confirm camera ownership before render.`);
        }
        if (/^(CUR-004|CUR-02[2-5])$/i.test(pick.id) || /(que card|tags|^sic|webnas)/i.test(pick.resolved.file)) {
          console.warn(`  [WARN] ${pick.id} (${pick.resolved.file}) is excluded by default (non-Curhatorium batch file).`);
        }
      }
    }
    results[folder] = { files: dataFiles, picks: resolvedPicks, missing: false };
  }
  return results;
}

function auditScaffold() {
  console.log('\n=== 2. BOOK SCAFFOLD AUDIT ===');
  const html = fs.readFileSync(HTML_PATH, 'utf8');
  const tokensCss = fs.readFileSync(TOKENS_PATH, 'utf8');
  const manifest = JSON.parse(fs.readFileSync(MANIFEST_PATH, 'utf8'));

  let errors = 0;
  const fail = (msg) => {
    console.error(`[FAIL] ${msg}`);
    errors++;
  };

  // Check 16 pages & recto/verso alternation
  const pageMatches = [...html.matchAll(/<section\s+class="page\s+(recto|verso)[^"]*"[^>]*data-page="(\d+)"[^>]*data-content-id="([^"]+)"/g)];
  if (pageMatches.length !== 16) {
    fail(`Expected 16 <section class="page"> elements, found ${pageMatches.length}`);
  } else {
    console.log(`[OK] Found ${pageMatches.length} book pages.`);
  }

  for (let i = 0; i < pageMatches.length; i++) {
    const [, side, numStr, cid] = pageMatches[i];
    const expectedNum = i + 1;
    const expectedSide = expectedNum % 2 === 1 ? 'recto' : 'verso';
    if (Number(numStr) !== expectedNum) fail(`Page order mismatch at index ${i}: got ${numStr}, expected ${expectedNum}`);
    if (side !== expectedSide) fail(`Page ${expectedNum} (${cid}) has side "${side}", expected "${expectedSide}"`);
  }

  // Check cover & back cover have no folio
  const coverSection = html.match(/<section[^>]*data-page="1"[\s\S]*?<\/section>/);
  const backSection = html.match(/<section[^>]*data-page="16"[\s\S]*?<\/section>/);
  if (coverSection && coverSection[0].includes('page-folio')) fail('Cover (p. 1) must not carry a folio.');
  if (backSection && backSection[0].includes('page-folio')) fail('Back Cover (p. 16) must not carry a folio.');

  // Verify all font files in tokens.css exist
  const fontUrls = [...tokensCss.matchAll(/url\(['"]([^'"]+)['"]\)/g)].map((m) => m[1]);
  let fontOk = 0;
  for (const rel of fontUrls) {
    const abs = path.resolve(path.dirname(TOKENS_PATH), rel);
    if (!fs.existsSync(abs)) fail(`Missing font file: ${abs}`);
    else fontOk++;
  }
  console.log(`[OK] Verified ${fontOk}/${fontUrls.length} local OFL font declarations.`);

  // Verify all <img src="..."> in index.html exist and stay inside 03_optimized_assets
  const imgSrcs = [...html.matchAll(/<img\s+[^>]*src="([^"]+)"/g)].map((m) => m[1]);
  let imgOk = 0;
  for (const src of imgSrcs) {
    const abs = path.resolve(BOOK_DIR, src);
    const relFromRoot = path.relative(ROOT_DIR, abs);
    if (!relFromRoot.startsWith('03_optimized_assets' + path.sep)) {
      fail(`Image outside 03_optimized_assets: ${src} -> ${relFromRoot}`);
    } else if (!fs.existsSync(abs)) {
      fail(`Missing image asset: ${abs}`);
    } else {
      imgOk++;
    }
  }
  console.log(`[OK] Verified ${imgOk}/${imgSrcs.length} image assets inside 03_optimized_assets/.`);

  // Verify manifest assets exist
  let manifestAssets = 0;
  for (const page of manifest.pages) {
    for (const asset of page.assets) {
      manifestAssets++;
      const abs = path.resolve(BOOK_DIR, asset.relative_path);
      if (!fs.existsSync(abs)) {
        fail(`Manifest asset missing on p.${page.book_page}: ${asset.asset_id} -> ${abs}`);
      }
    }
  }
  console.log(`[OK] Verified ${manifestAssets} mapped assets in assets-manifest.json.`);

  // Compliance check against excluded/forbidden terms (base64-encoded so public repo stays clean)
  const forbiddenB64 = [
    'dmVudHVyZSBzdHVkaW8=',
    'cGttLXJl',
    'a2VybGluYQ==',
    'aXBpdGV4',
    'c2Vhc29uIDI=',
    'b2N1c2NhbnYy',
    'c2ludGFrcyB2',
    'c2ludGFrcyBpIGNoYWly',
    'ODJhNTg3Mjg0',
    'ODI1YTg3Mjg0',
    'YmxhY2stYm94',
    'cDJtdw==',
    'Z2VtYSBiZWxhamFy',
    'bWluaXN0cnkgb2YgZWR1Y2F0aW9u',
    'b3BlbiB0byBpbnRlcm5zaGlwcw==',
    'a2FtZXJhIGthayBkaXZh',
    'aHAgYW5nZ2E=',
    'cmV0cnkta2F0YWxvZy1jY3R2',
    'c2ljMXk1Yg==',
    'd2VibmFz',
    'cXVlIGNhcmQ=',
  ];
  const combinedText = (html + '\n' + JSON.stringify(manifest)).toLowerCase();
  for (const b64 of forbiddenB64) {
    const term = Buffer.from(b64, 'base64').toString('utf8');
    if (combinedText.includes(term)) {
      fail(`Forbidden/excluded term detected in scaffold: "${term}"`);
    }
  }
  if (/\b(accepted|published|presented|gpa)\b/i.test(html)) {
    fail('Forbidden publication/GPA claim detected in index.html');
  }
  console.log('[OK] Compliance scan passed with 0 forbidden or excluded strings.');

  if (errors > 0) {
    console.error(`\nAudit finished with ${errors} error(s).`);
    process.exit(1);
  }
  console.log('\nPhase 1 audit PASSED. Ready for Phase 2 once p. 14 photo picks are confirmed.');
}

const sheetIndex = loadContactSheetIndex();
console.log(`Loaded ${sheetIndex.size} contact-sheet index entries.`);
inspectManualDrops(sheetIndex);
auditScaffold();
