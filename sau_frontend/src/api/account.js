import { http } from '@/utils/request'

export const accountApi = {
  getAccounts: () => http.get('/getAccounts', {}, { timeout: 12000 }),
  getValidAccounts: () => http.get('/getValidAccounts'),
  updateAccount: data => http.post('/updateUserinfo', data),
  deleteAccount: id => http.get('/deleteAccount', { id })
}
