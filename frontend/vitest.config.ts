import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: 'src/test/setup.ts',
    restoreMocks: true,
    // Not Pakistan time on purpose: dates must not depend on the device's time zone.
    env: { TZ: 'America/New_York' },
    reporters: ['default', 'junit'],
    outputFile: { junit: 'test-results/unit.xml' },
  },
})
