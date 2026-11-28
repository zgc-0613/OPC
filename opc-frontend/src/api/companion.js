import request from './request'

export const getCompanionStatus = () => request.get('/public/companion/status')

export const askCompanion = (payload) => request.post('/public/companion/chat', payload, { timeout: 45000 })
