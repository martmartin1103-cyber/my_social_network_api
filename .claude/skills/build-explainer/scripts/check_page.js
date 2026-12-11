// Contrôle visuel et technique de la page générée (Playwright).
// Usage : node check_page.js <index.html> <dossier_captures_ecran>
// Vérifie : aucune erreur JS, pas de défilement horizontal à 1280 et 400 px,
// chaque étape s'ouvre, chaque cas du trajet s'affiche. Sort en code 1 sinon.
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [file, outDir = '.'] = process.argv.slice(2);
  if (!file) { console.error('usage : node check_page.js index.html [dossier]'); process.exit(2); }
  const url = 'file://' + path.resolve(file);
  const browser = await chromium.launch();
  let bad = 0;
  for (const [w, h, scheme] of [[1280, 900, 'light'], [400, 850, 'dark']]) {
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1, colorScheme: scheme });
    const errs = [];
    page.on('pageerror', e => errs.push(e.message));
    page.on('console', m => { if (m.type() === 'error' && !/fonts\.(googleapis|gstatic)/.test(m.text())) errs.push(m.text()); });
    await page.goto(url);
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(outDir, `explainer_${w}.png`) });
    const n = await page.locator('.wp').count();
    for (let i = 0; i < n; i++) {
      await page.locator(`.wp[data-i="${i}"]`).dispatchEvent('click');
      const tabs = await page.locator('#station .tab').count();
      if (!tabs) { errs.push(`étape ${i + 1} : aucune requête affichée`); }
    }
    const cases = await page.locator('.case').count();
    for (let i = 0; i < cases; i++) await page.locator('.case').nth(i).click();
    const sw = await page.evaluate(() => document.documentElement.scrollWidth);
    if (sw > w) errs.push(`défilement horizontal : ${sw}px pour ${w}px`);
    await page.locator('.wp').first().dispatchEvent('click');
    await page.screenshot({ path: path.join(outDir, `explainer_${w}_full.png`), fullPage: true });
    console.log(`${w}px : ${n} étapes, ${cases} cas, ${errs.length ? 'ERREURS :\n  ' + errs.join('\n  ') : 'OK'}`);
    bad += errs.length;
  }
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
