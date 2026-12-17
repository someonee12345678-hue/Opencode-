// Renders Qwen's public terms pages (they need JavaScript) and saves their text.
// Public pages only: no sign-in, no cookies kept. Run by .github/workflows/qwen-terms-read.yml.
import { chromium } from 'playwright';
import { mkdirSync, writeFileSync } from 'node:fs';

const start = ['https://qwen.ai/termsservice', 'https://chat.qwen.ai/'];
const out = 'tools/qwen-terms/out';
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage();
const seen = new Set();
const queue = [...start];
const index = [];
while (queue.length && seen.size < 8) {
  const url = queue.shift();
  if (seen.has(url)) continue;
  seen.add(url);
  try {
    await page.goto(url, { waitUntil: 'networkidle', timeout: 60000 });
    await page.waitForTimeout(4000);
    const text = await page.evaluate(() => document.body.innerText);
    const links = await page.evaluate(() => [...document.querySelectorAll('a[href]')]
      .map(a => ({ href: a.href, text: (a.innerText || '').trim() }))
      .filter(l => /term|policy|polic|usage|agreement|legal|privacy|条款|协议|政策/i.test(l.href + ' ' + l.text)));
    const name = String(seen.size).padStart(2, '0') + '.txt';
    writeFileSync(`${out}/${name}`, `URL: ${url}\nFinal URL: ${page.url()}\nRead at: ${new Date().toISOString()}\n\n${text}\n\nLINKS:\n${links.map(l => l.text + ' -> ' + l.href).join('\n')}\n`);
    index.push(`${name} ${url} -> ${page.url()} (${text.length} chars)`);
    for (const l of links) {
      if (/^https:\/\/([a-z0-9-]+\.)*(qwen\.ai|qwenlm\.ai|alibabacloud\.com|aliyun\.com|alicdn\.com)\//.test(l.href)
          && /term|polic|usage|agreement|条款|协议|政策/i.test(l.href + ' ' + l.text)) queue.push(l.href.split('#')[0]);
    }
  } catch (e) {
    index.push(`FAILED ${url}: ${e.message.split('\n')[0]}`);
  }
}
writeFileSync(`${out}/INDEX.txt`, index.join('\n') + '\n');
await browser.close();
