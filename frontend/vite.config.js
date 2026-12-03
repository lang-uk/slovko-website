import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  build: { manifest: true },
  server: {
    host: '127.0.0.1',
    proxy: Object.fromEntries(['/api', '/en/api', '/static', '/news', '/en/news', '/feed.xml', '/en/feed.xml', '/sitemap.xml', '/en/sitemap.xml', '/robots.txt'].map(path => [path, 'http://127.0.0.1:8765'])),
  },
});
