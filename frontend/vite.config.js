import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from "path"

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return
          if (
            id.includes('framer-motion') ||
            id.includes('motion-dom') ||
            id.includes('motion-utils') ||
            id.includes('/motion/') ||
            id.includes('\\motion\\') ||
            id.includes('gsap')
          ) {
            return 'motion'
          }
          if (id.includes('lucide-react') || id.includes('@radix-ui')) return 'ui-vendor'
          if (id.includes('/react/') || id.includes('\\react\\') || id.includes('react-dom') || id.includes('scheduler')) {
            return 'react-vendor'
          }
        },
      },
    },
  },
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
