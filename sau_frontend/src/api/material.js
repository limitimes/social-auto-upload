import { API_BASE, http } from '@/utils/request'

export const mediaURL = path => `${API_BASE}/getFile?filename=${encodeURIComponent(path)}`
export const materialApi = {
  getAllMaterials: () => http.get('/getFiles', {}, { timeout: 12000 }),
  uploadMaterial: (formData, progress) => http.upload('/uploadSave', formData, progress),
  deleteMaterial: id => http.get('/deleteFile', { id }),
  downloadMaterial: mediaURL,
  getMaterialPreviewUrl: mediaURL
}
