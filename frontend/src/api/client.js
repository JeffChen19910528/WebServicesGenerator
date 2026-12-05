import axios from 'axios'

export function fetchFrameworks() {
  return axios.get('/api/frameworks')
}

export function generateProject(service, framework) {
  return axios.post(
    '/api/generate',
    { service, framework },
    { responseType: 'blob' }
  )
}

export function generateTests(service, testTypes) {
  return axios.post(
    '/api/generate-tests',
    { service, test_types: testTypes },
    { responseType: 'blob' }
  )
}

export function connectDatabase(payload) {
  return axios.post('/api/database/connect', payload)
}

export function loadDatabaseSchema(payload) {
  return axios.post('/api/database/schema', payload)
}

export function generateDatabaseService(payload) {
  return axios.post('/api/database/generate-service', payload)
}

// 下載類請求使用 responseType: 'blob'，錯誤訊息需要先把 blob 讀回文字
export async function errorDetail(error) {
  let data = error.response?.data
  try {
    if (typeof data?.text === 'function') data = JSON.parse(await data.text())
  } catch {
    return ''
  }
  return typeof data?.detail === 'string' ? data.detail : ''
}
