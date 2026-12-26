import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from "path"

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": path.resolve(__dirname, "./src") },
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        configure(proxy) {
          proxy.on('error', (error, _request, response) => {
            if (error.code !== 'ECONNREFUSED' || response.headersSent || response.writableEnded) return
            response.writeHead(503, { 'Content-Type': 'application/json' })
            response.end(JSON.stringify({ code: 'BACKEND_UNREACHABLE' }))
          })
        },
      },
    },
  },
})
