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
