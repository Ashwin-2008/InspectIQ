import react from '@vitejs/plugin-react'

export default {
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8011', changeOrigin: true },
      '/inspection-media': { target: 'http://127.0.0.1:8011', changeOrigin: true },
    },
  },
}
