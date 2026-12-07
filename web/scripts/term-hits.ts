// 피드 하루치에서 용어 밑줄이 어디에 그어지는지 카드별로 뽑는다(오탐 점검용).
// 실행: npx vite-node scripts/term-hits.ts [피드 JSON 경로]
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createMatcher, markTexts, type GlossaryEntry } from '../src/lib/glossary';
const root = fileURLToPath(new URL('../', import.meta.url));
const g = JSON.parse(readFileSync(root + 'src/lib/glossary.json', 'utf8')) as GlossaryEntry[];
const feed = JSON.parse(readFileSync(process.argv[2] ?? root + 'public/data/2026-12-07.json', 'utf8'));
const m = createMatcher(g);
const cat = Object.fromEntries(g.map((e) => [e.term, e.cat]));
let total = 0;
for (const s of feed.sections) for (const c of s.cards) {
  let texts: string[] = [];
  if (s.id === 'ai' || s.id === 'app_update') texts = [...(c.summary ?? []), c.why ?? '', c.changed ?? '', c.tech ?? '', c.domain ?? ''];
  else if (s.id === 'adoption') texts = [c.lead ?? (c.summary ?? [])[0] ?? '', c.problem ?? '', c.tech ?? '', c.result ?? ''];
  else if (s.id === 'pm') texts = (c.points ?? []).slice(0, 3);
  else continue;
  const hits: string[] = [];
  markTexts(texts, m).forEach((ps, ti) => {
    let at = 0;
    for (const p of ps) {
      if (p.term) {
        const t = texts[ti];
        hits.push(`${p.term}[${cat[p.term]}] «…${t.slice(Math.max(0, at - 8), at + p.text.length + 8)}…»`);
      }
      at += p.text.length;
    }
  });
  total += hits.length;
  console.log(`## ${s.id} ${c.id} ${c.title.slice(0, 40)} (${hits.length})`);
  for (const h of hits) console.log('  - ' + h);
}
console.log('TOTAL', total);
