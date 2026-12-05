import '@testing-library/jest-dom'

// jsdom does not implement URL.createObjectURL/revokeObjectURL;
// define them so vi.spyOn can spy on them in tests.
if (!window.URL.createObjectURL) {
  window.URL.createObjectURL = () => 'blob:mock'
}
if (!window.URL.revokeObjectURL) {
  window.URL.revokeObjectURL = () => {}
}

import { afterEach, vi } from 'vitest'

// vitest 4 起 restoreAllMocks 不再清除 vi.mock 自動模擬的呼叫紀錄
afterEach(() => {
  vi.clearAllMocks()
})
