import { fileURLToPath, URL } from 'node:url';
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

const projectRoot = fileURLToPath(new URL('../', import.meta.url));

// The frontend talks to the FastAPI service through VITE_API_BASE_URL.
// During development the browser calls the API directly; the backend must
// allow this origin through CORS. No proxy is configured so that the
// production behaviour matches development.
export default defineConfig({
  envDir: projectRoot,
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    strictPort: false,
  },
  test: {
    env: { VITE_DATA_SOURCE: 'mock' },
    environment: 'jsdom',
    globals: false,
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
});
