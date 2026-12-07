/// <reference types="vitest/config" />
import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { VitePWA } from 'vite-plugin-pwa';
import { runtimeCaching } from './sw-routes';
import { svelteTesting } from '@testing-library/svelte/vite';

export default defineConfig({
  base: '/trend-feed/',
  plugins: [
    svelte(),
    svelteTesting(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icons/apple-touch-icon.png', 'icons/icon.svg'],
      manifest: {
        name: '트렌드피드',
        short_name: '트렌드',
        description: '하루 5분, AI와 앱 트렌드',
        lang: 'ko',
        display: 'standalone',
        start_url: '/trend-feed/',
        scope: '/trend-feed/',
        theme_color: '#f2f4f6',
        background_color: '#f2f4f6',
        icons: [
          { src: 'icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: 'icons/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // 앱 껍데기만 미리 저장한다. 데이터(data/**)는 아래 runtimeCaching과 offline.ts의 precacheRecent가 채운다.
        globPatterns: ['**/*.{js,css,html,svg,png,webmanifest}'],
        globIgnores: ['data/**'],
        runtimeCaching,
      },
    }),
  ],
  test: {
    environment: 'jsdom',
    include: ['tests/**/*.test.ts'],
    setupFiles: ['tests/setup.ts'],
  },
});
