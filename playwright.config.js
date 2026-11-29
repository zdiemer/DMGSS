const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
  // Full-RAM documents need parsing/reload headroom; specs bound CPU progress separately.
  testDir: './tests', timeout: 120000, workers: 1,
  // Distribute independent tests across CI shards, still one browser per runner.
  fullyParallel: true,
  // Full-map style evaluation can itself exceed five seconds on shared runners.
  expect: {timeout:30000},
  use: { baseURL: 'http://127.0.0.1:8080', javaScriptEnabled: false, screenshot: 'only-on-failure' },
  // CI shares fixtures from its exact checkout. Local runs still generate all
  // fixtures; large cartridge-RAM cases exceeded the old ten-minute setup cap.
  webServer: { timeout:process.env.DMGSS_PREBUILT_FIXTURES==='1'?180000:1800000, command: 'bash .github/scripts/browser-server.sh', url: 'http://127.0.0.1:8080', reuseExistingServer: false },
  projects: [
    { name: 'desktop', use: { browserName: 'chromium', viewport: { width: 1440, height: 1000 } } },
    { name: 'chromium-mobile', use: { browserName: 'chromium', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
    { name: 'webkit-mobile', testMatch: /(compatibility|portable|checkpoint|automatic|converter|conformance|alu|bits|high|interrupts|timing|timer|serial|rom|memory|mbc1|cartram|lcd|palette|vram|background|uploads|startup|joypad|oam|bus|unused|window|window_upload|objects|object_upload|apu|dma|halt)\.spec\.js/, use: { browserName: 'webkit', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
});
