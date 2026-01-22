import axios from 'axios'

const api = axios.create({
  baseURL: 'http://localhost:4321',
  timeout: 60000,
})

// Attach JWT if present
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('hc_token')
  if (token) {
    config.headers = config.headers || {}
    config.headers['Authorization'] = `Bearer ${token}`
  }
  return config
})

export default api
