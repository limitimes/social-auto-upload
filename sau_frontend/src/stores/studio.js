import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { accountApi } from '@/api/account'
import { materialApi } from '@/api/material'
export { mediaURL } from '@/api/material'

export const platforms = [
  { id: 3, name: '抖音' },
  { id: 2, name: '视频号' },
  { id: 1, name: '小红书' },
  { id: 4, name: '快手' }
]
export const kindNames = { video: '视频', image: '图片', other: '其他' }
export function mediaKind(name) {
  if (/\.(mp4|mov|m4v|webm|mkv|flv|avi|wmv)$/i.test(name)) return 'video'
  if (/\.(jpe?g|png|bmp|webp|gif|avif)$/i.test(name)) return 'image'
  return 'other'
}
export function localDate(value) {
  if (!value) return '—'
  const date = new Date(value.replace(' ', 'T') + (/Z|[+-]\d\d:\d\d$/.test(value) ? '' : 'Z'))
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString('zh-CN', {
        hour12: false,
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        year: 'numeric'
      })
}
function parseAccounts(rows) {
  return rows.map(([id, type, filePath, name, status]) => ({
    id,
    type,
    filePath,
    name,
    status,
    platform: platforms.find((p) => p.id === type)?.name || '未知平台'
  }))
}

export const useStudio = defineStore('studio', () => {
  const accounts = ref([]),
    files = ref([])
  const accountError = ref(''),
    fileError = ref('')
  const loading = ref(false),
    checking = ref(false),
    syncedAt = ref(null)
  const videos = computed(() => files.value.filter((f) => f.kind === 'video'))
  const connected = computed(() => accounts.value.filter((a) => a.status === 1))
  let generation = 0

  // 账号与素材独立容错，旧请求不得覆盖后续上传或登录结果。
  async function refresh() {
    const current = ++generation
    loading.value = true
    const [people, media] = await Promise.allSettled([
      accountApi.getAccounts(),
      materialApi.getAllMaterials()
    ])
    if (current !== generation) return
    try {
      if (people.status === 'fulfilled' && Array.isArray(people.value.data)) {
        accounts.value = parseAccounts(people.value.data)
        accountError.value = ''
      } else accountError.value = people.reason?.message || '账号列表读取失败'
      if (media.status === 'fulfilled' && Array.isArray(media.value.data)) {
        files.value = media.value.data
          .map((f) => ({ ...f, kind: mediaKind(f.filename) }))
          .sort((a, b) => b.id - a.id)
        fileError.value = ''
      } else fileError.value = media.reason?.message || '素材列表读取失败'
      if (!fileError.value && !accountError.value) syncedAt.value = new Date()
    } finally {
      loading.value = false
    }
  }
  async function checkAccounts() {
    if (checking.value) return
    checking.value = true
    try {
      await accountApi.getValidAccounts()
      await refresh()
      if (accountError.value) throw new Error(accountError.value)
      return accounts.value
    } finally {
      checking.value = false
    }
  }
  return {
    accounts,
    files,
    loading,
    checking,
    accountError,
    fileError,
    videos,
    connected,
    syncedAt,
    refresh,
    checkAccounts
  }
})
