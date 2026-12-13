import { readFileSync } from 'node:fs';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react(), {
    name: 'slovko-wordnet-converter',
    generateBundle() {
      this.emitFile({
        type: 'asset', fileName: 'assets/export_wordnet.py',
        source: readFileSync(new URL('../scripts/export_wordnet.py', import.meta.url)),
      });
    },
  }, {
    name: 'slovko-memorial',
    transformIndexHtml(html, { originalUrl, path }) {
      const language = /^\/en(?:[/?#]|$)/.test(originalUrl ?? path) ? 'en' : 'uk';
      const template = new URL(`../lexicon/templates/lexicon/memorial/${language}.html`, import.meta.url);
      return html.replace('<!-- memorial -->', readFileSync(template, 'utf8').trimEnd());
    },
  }],
  build: { manifest: true },
  server: {
    host: '127.0.0.1',
    proxy: Object.fromEntries(['/api', '/en/api', '/static', '/news', '/en/news', '/data-license', '/en/data-license',
      '/data-guide', '/en/data-guide', '/assets/export_wordnet.py', '/feed.xml', '/en/feed.xml',
      '/sitemap.xml', '/en/sitemap.xml', '/robots.txt'].map(path => [path, 'http://127.0.0.1:8765'])),
  },
});
