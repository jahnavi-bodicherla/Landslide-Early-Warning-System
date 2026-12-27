import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    css: false,
    testTimeout: 30000,
    pool: 'forks',
    // The suite drives ONE shared backend: a file that restarts the demo must
    // not run while another file is reading state.
    fileParallelism: false,
    sequence: { concurrent: false },
  },
})
