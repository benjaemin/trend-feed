// 앱 아이콘 SVG → PNG. `npm run icons`로 다시 만든다(sharp 필요).
// - icon.svg: 둥근 모서리, 파비콘·일반 아이콘
// - icon-192/512.png: 둥근 모서리(투명 배경)
// - icon-maskable-512.png, apple-touch-icon.png: 꽉 찬 사각형(기기가 모양을 잘라 씀), 마크는 안전 영역 안
import sharp from 'sharp';
import { writeFileSync, mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const out = fileURLToPath(new URL('../public/icons/', import.meta.url));
mkdirSync(out, { recursive: true });

const defs = `<defs>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#4f9bff"/>
    <stop offset="1" stop-color="#1b64da"/>
  </linearGradient>
</defs>`;

// 오르는 꺾은선(트렌드)과 앞서가는 점 하나. 1024 좌표계, 묶음의 중심을 (512,512)에 맞춘다.
function mark(scale = 1) {
  const t = `translate(512 512) scale(${scale}) translate(-531 -475)`;
  return `<g transform="${t}">
    <polyline points="262,650 420,492 548,598 724,410" fill="none" stroke="#fff"
      stroke-width="92" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="806" cy="300" r="46" fill="#fff" opacity="0.7"/>
  </g>`;
}

function svg({ rounded, scale }) {
  const bg = rounded
    ? `<rect width="1024" height="1024" rx="232" fill="url(#g)"/>`
    : `<rect width="1024" height="1024" fill="url(#g)"/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">${defs}${bg}${mark(scale)}</svg>`;
}

const rounded = svg({ rounded: true, scale: 1 });
const square = svg({ rounded: false, scale: 1 });
const maskable = svg({ rounded: false, scale: 0.78 });

writeFileSync(out + 'icon.svg', rounded);
const png = (s, size, name) => sharp(Buffer.from(s)).resize(size, size).png().toFile(out + name);
await Promise.all([
  png(rounded, 192, 'icon-192.png'),
  png(rounded, 512, 'icon-512.png'),
  png(maskable, 512, 'icon-maskable-512.png'),
  png(square, 180, 'apple-touch-icon.png'),
]);
console.log('icons written to', out);
