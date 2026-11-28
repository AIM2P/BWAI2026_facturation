import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath, URL } from 'node:url';

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  optimizeDeps: {
    exclude: ['lucide-react'],
  },
  server: {
    // En développement, /api est relayé vers le backend FastAPI (python -m uvicorn backend.main:app)
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
});
