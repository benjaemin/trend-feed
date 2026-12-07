import { mount } from 'svelte';
import './styles/theme.css';
import App from './App.svelte';
import { precacheRecent } from './lib/offline';

const app = mount(App, { target: document.getElementById('app')! });

// 렌더를 막지 않게, 화면이 뜬 뒤 한가할 때 최근 피드를 미리 저장한다.
const idle = (fn: () => void) => ('requestIdleCallback' in window ? requestIdleCallback(fn) : setTimeout(fn, 1500));
idle(() => void precacheRecent());

export default app;
