// Define the browser globals Vite normally injects, then load the app.
globalThis.process = globalThis.process || { env: { NODE_ENV: 'production' } }
import('./main.jsx')
