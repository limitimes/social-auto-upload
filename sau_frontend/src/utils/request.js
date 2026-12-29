import axios from 'axios'

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')
const request = axios.create({ baseURL: API_BASE })

// 只解析业务接口的响应；二进制文件、事件流与开放文档单独读取。
request.interceptors.response.use(
  ({ data }) => {
    if (data?.code === 200 || data?.success === true) return data
    throw new Error(data?.msg || '接口返回格式异常')
  },
  (error) => {
    if (error.code === 'ECONNABORTED') throw new Error('请求超时，请检查本地服务状态')
    if (!error.response) throw new Error('无法连接本地服务，请确认后端已启动')
    const { status, data } = error.response
    if (status === 413) throw new Error('文件超过服务器的 160 MB 请求限制')
    const message = data?.msg || data?.message || `请求失败（HTTP ${status}）`
    throw new Error(message)
  }
)

export const http = {
  get: (url, params, config = {}) => request.get(url, { params, ...config }),
  post: (url, data, config = {}) => request.post(url, data, config),
  upload: (url, formData, onUploadProgress) => request.post(url, formData, { onUploadProgress })
}
export default request
