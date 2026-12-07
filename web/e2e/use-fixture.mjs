// e2e는 public/data(매일 봇이 바꾸는 실제 피드)가 아니라 고정된 e2e/fixtures/data로 돈다.
// 빌드 결과 dist/data를 고정 데이터로 통째로 바꾼다. 배포용 빌드에는 영향이 없다(배포는 따로 npm run build).
import { cpSync, mkdirSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const src = fileURLToPath(new URL('./fixtures/data/', import.meta.url));
const dst = fileURLToPath(new URL('../dist/data/', import.meta.url));
rmSync(dst, { recursive: true, force: true });
mkdirSync(dst, { recursive: true });
cpSync(src, dst, { recursive: true });
console.log(`[e2e] dist/data <- e2e/fixtures/data`);
