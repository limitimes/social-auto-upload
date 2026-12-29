<template>
  <div class="account-management">
    <div class="page-head">
      <div>
        <h1>账号管理</h1>
        <p>
          {{
            studio.checking
              ? '正在逐个验证所有账号，完成后会自动更新状态。'
              : '登录状态来自上次记录，可手动验证全部账号。'
          }}
        </p>
      </div>
      <div class="toolbar">
        <button class="btn" :disabled="busy || !studio.accounts.length" @click="checkAccounts">
          <el-icon :class="{ 'is-loading': studio.checking }"><Refresh /></el-icon>
          {{ studio.checking ? '验证中' : '验证全部' }}
        </button>
        <button class="btn primary" :disabled="studio.checking || working" @click="openLogin(selected)">
          <el-icon><Plus /></el-icon>添加账号
        </button>
      </div>
    </div>

    <section class="panel account-panel" aria-label="平台账号">
      <div class="toolbar filters">
        <div class="platforms" role="group" aria-label="按平台筛选">
          <button
            v-for="item in filters"
            :key="item.id"
            :aria-pressed="selected === item.id"
            @click="selectPlatform(item.id)"
          >
            {{ item.name }}<span>{{ item.count }}</span>
          </button>
        </div>
        <el-input
          v-model="search"
          class="search"
          clearable
          prefix-icon="Search"
          placeholder="搜索账号名称或编号"
          aria-label="搜索账号名称或编号"
          @input="route.query.focus && selectPlatform(selected)"
        />
      </div>

      <div v-if="studio.loading && !studio.accounts.length" class="empty" role="status">
        <el-icon class="is-loading"><Loading /></el-icon>正在读取账号
      </div>
      <div v-else-if="studio.accountError && !studio.accounts.length" class="empty" role="alert">
        <el-icon><Warning /></el-icon>
        <h2>无法读取账号列表</h2>
        <button class="btn" @click="studio.refresh()">重新加载</button>
      </div>
      <div v-else-if="!studio.accounts.length" class="empty">
        <div class="platform-preview">
          <PlatformMark v-for="item in platforms" :key="item.id" :type="item.id" />
        </div>
        <h2>还没有发布账号</h2>
        <p>选择平台，填写账号名称，再用手机扫码登录。</p>
        <button class="btn" :disabled="studio.checking" @click="openLogin(selected)">添加第一个账号</button>
      </div>
      <div v-else-if="!rows.length" class="empty" role="status">
        <el-icon><Search /></el-icon>
        <h2>没有符合条件的账号</h2>
        <button class="btn" @click="resetFilters">清空筛选</button>
      </div>
      <template v-else>
        <div class="row headings" aria-hidden="true">
          <span>账号名称</span><span>平台</span><span>登录状态</span><span>操作</span>
        </div>
        <ul class="accounts">
          <li v-for="account in rows" :key="account.id" class="row">
            <div class="identity">
              <PlatformMark :type="account.type" />
              <div>
                <strong>{{ account.name }}</strong>
                <small
                  ><span>{{ account.platform }} · </span>#{{ account.id }}</small
                >
              </div>
            </div>
            <span class="platform">{{ account.platform }}</span>
            <span class="status" :class="{ expired: account.status !== 1 }">{{
              account.status === 1 ? '可用' : '已失效'
            }}</span>
            <div class="actions">
              <router-link
                v-if="account.status === 1"
                class="action"
                :to="`/publish-center?account=${account.id}`"
              >
                <el-icon><Promotion /></el-icon>发视频
              </router-link>
              <button v-else class="action" :disabled="busy" @click="openLogin(account.type, account)">
                重新扫码
              </button>
              <el-dropdown
                trigger="click"
                placement="bottom-end"
                :disabled="busy"
                @command="handleAction($event, account)"
              >
                <button
                  class="more"
                  :disabled="busy"
                  :aria-label="`${account.name} 的更多操作`"
                  title="更多操作"
                >
                  <el-icon><MoreFilled /></el-icon>
                </button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="rename"
                      ><el-icon><EditPen /></el-icon>修改名称</el-dropdown-item
                    >
                    <el-dropdown-item v-if="account.status === 1" command="login"
                      ><el-icon><Refresh /></el-icon>重新扫码</el-dropdown-item
                    >
                    <el-dropdown-item command="import" divided
                      ><el-icon><Upload /></el-icon>导入会话文件</el-dropdown-item
                    >
                    <el-dropdown-item command="export"
                      ><el-icon><Download /></el-icon>导出会话文件</el-dropdown-item
                    >
                    <el-dropdown-item command="delete" divided
                      ><span class="danger"
                        ><el-icon><Delete /></el-icon>删除账号</span
                      ></el-dropdown-item
                    >
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </li>
        </ul>
        <div class="summary muted" role="status">
          当前 {{ rows.length }} 个账号，其中 {{ available }} 个可用，{{ rows.length - available }} 个已失效
        </div>
      </template>
    </section>
    <input ref="filePicker" type="file" hidden accept=".json" @change="importSession" />
    <AccountLogin v-if="login" :initial="login" @closed="login = null" @added="onAdded" />
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { accountApi } from '@/api/account'
import { useStudio, platforms } from '@/stores/studio'
import { API_BASE, http } from '@/utils/request'
import PlatformMark from '@/components/PlatformMark.vue'
import AccountLogin from '@/components/AccountLogin.vue'

const studio = useStudio()
const route = useRoute()
const router = useRouter()
const search = ref('')
const login = ref(null)
const filePicker = ref(null)
const working = ref(false)
const busy = computed(() => working.value || studio.loading || studio.checking)
const platformId = (value) => platforms.find((item) => String(item.id) === value)?.id || 0
const selected = computed(() => platformId(route.query.platform))
const filters = computed(() => [
  { id: 0, name: '全部', count: studio.accounts.length },
  ...platforms.map((item) => ({ ...item, count: studio.accounts.filter((a) => a.type === item.id).length }))
])
const rows = computed(() => {
  const keyword = search.value.trim().toLowerCase()
  return studio.accounts
    .filter((account) => {
      if (selected.value && account.type !== selected.value) return false
      if (/^#\d+$/.test(keyword)) return `#${account.id}` === keyword
      return String(account.name).toLowerCase().includes(keyword) || String(account.id).includes(keyword)
    })
    .sort((a, b) => b.id - a.id)
})
const available = computed(() => rows.value.filter((account) => account.status === 1).length)

// 工作空间搜索用编号定位同名账号，切换筛选后恢复普通搜索。
watch(
  () => route.query.focus,
  (id, previous) => {
    if (typeof id === 'string' && /^\d+$/.test(id)) search.value = `#${id}`
    else if (previous && search.value === `#${previous}`) search.value = ''
  },
  { immediate: true }
)
watch(
  () => route.query.add,
  (value) => {
    if (value === undefined) return
    const type = platformId(value)
    if (value === 'all' || type) openLogin(type)
    router.replace({ query: { ...route.query, add: undefined } })
  },
  { immediate: true }
)

function selectPlatform(id) {
  router.replace({ query: { ...route.query, platform: id || undefined, focus: undefined } })
}

function resetFilters() {
  search.value = ''
  selectPlatform(0)
}

function openLogin(type, account) {
  if (account && !platforms.some((p) => p.id === type)) return ElMessage.warning('该平台暂不支持扫码登录')
  login.value = { type, id: account?.id, name: account?.name }
}

function onAdded(type) {
  search.value = ''
  selectPlatform(selected.value ? type : 0)
  studio.refresh()
}

async function checkAccounts() {
  if (busy.value) return
  try {
    await studio.checkAccounts()
    const expired = studio.accounts.filter((account) => account.status !== 1).length
    ElMessage.success(`已验证 ${studio.accounts.length} 个账号，${expired} 个已失效`)
  } catch (error) {
    ElMessage.error(`验证失败：${error.message}`)
  }
}

const confirmOptions = { cancelButtonText: '取消', type: 'warning', closeOnClickModal: false }
const label = (account) => `${account.platform}「${account.name}」#${account.id}`
let importTarget = null

async function handleAction(action, account) {
  if (busy.value) return
  if (action === 'login') return openLogin(account.type, account)
  if (action === 'import') {
    importTarget = account
    filePicker.value.click()
    return
  }
  working.value = true
  try {
    if (action === 'rename') {
      const { value } = await ElMessageBox.prompt(`为 ${label(account)} 设置新名称`, '修改账号名称', {
        inputValue: account.name,
        inputPattern: /\S/,
        inputErrorMessage: '请输入账号名称',
        confirmButtonText: '保存',
        cancelButtonText: '取消',
        closeOnClickModal: false
      })
      if (value.trim() === account.name) return
      await accountApi.updateAccount({ id: account.id, type: account.type, userName: value.trim() })
      ElMessage.success('账号名称已更新')
      search.value = ''
    } else if (action === 'delete') {
      await ElMessageBox.confirm(
        `将删除 ${label(account)} 及其本地会话文件，无法撤销。不会注销平台账号。`,
        '删除账号？',
        {
          ...confirmOptions,
          confirmButtonText: '确认删除',
          confirmButtonClass: 'el-button--danger'
        }
      )
      await accountApi.deleteAccount(account.id)
      ElMessage.success('已删除本地账号记录')
    } else if (action === 'export') {
      await ElMessageBox.confirm(
        `即将导出 ${label(account)} 的会话。文件包含登录凭据，请妥善保管，不要分享给他人。`,
        '导出会话文件？',
        {
          ...confirmOptions,
          confirmButtonText: '导出文件'
        }
      )
      await exportSession(account)
      return
    } else return
    await studio.refresh()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error.message || '操作失败，请重试')
  } finally {
    working.value = false
  }
}

async function importSession(event) {
  const file = event.target.files[0]
  const account = importTarget
  event.target.value = ''
  importTarget = null
  if (!file || !account) return
  if (!file.name.endsWith('.json')) return ElMessage.warning('请选择 .json 格式的会话文件')
  working.value = true
  try {
    // 服务端会直接覆盖原文件，先检查基本格式，再由用户确认目标账号。
    const session = JSON.parse(await file.text())
    if (!Array.isArray(session?.cookies)) throw new SyntaxError('Invalid session format')
    await ElMessageBox.confirm(
      `将用「${file.name}」覆盖 ${label(account)} 的本地会话。请确认文件来源可信且属于该账号。`,
      '导入会话文件？',
      {
        ...confirmOptions,
        confirmButtonText: '确认覆盖'
      }
    )
    const form = new FormData()
    form.append('file', file)
    form.append('id', account.id)
    form.append('platform', account.platform)
    await http.upload('/uploadCookie', form)
    ElMessage.success('已导入会话。请点击“验证全部”更新登录状态。')
  } catch (error) {
    if (error === 'cancel' || error === 'close') return
    ElMessage.error(
      error instanceof SyntaxError
        ? '请选择从账号管理导出的 JSON 会话文件'
        : '会话导入失败，请检查文件和服务状态'
    )
  } finally {
    working.value = false
  }
}

async function exportSession(account) {
  // 下载二进制响应，不让请求地址或服务端文件名出现在页面中。
  const params = new URLSearchParams({ filePath: account.filePath })
  const response = await fetch(`${API_BASE}/downloadCookie?${params}`, { cache: 'no-store' })
  if (!response.ok) throw new Error('会话导出失败，请确认本地会话文件存在')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(await response.blob())
  link.download = `${account.platform}-${account.name}-${account.id}.json`.replace(/[\\/:*?"<>|]/g, '_')
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
</script>

<style lang="scss" scoped>
.account-panel {
  overflow: hidden;
  container-type: inline-size;
}
.filters {
  padding: 16px 20px;
  justify-content: space-between;
  border-bottom: 1px solid var(--line);
}
.platforms {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 8px 12px;
    min-height: 36px;
    color: var(--muted);
    border-radius: 8px;
    white-space: nowrap;
  }
  button:hover {
    color: var(--ink);
    background: var(--soft);
  }
  [aria-pressed='true'] {
    background: var(--subtle);
    color: var(--accent);
    font-weight: 600;
  }
  span {
    font: 13px var(--mono);
  }
}
.search {
  max-width: 240px;
}
.accounts {
  list-style: none;
  padding: 0;
  margin: 0;
}
.row {
  display: grid;
  align-items: center;
  grid-template-columns: minmax(0, 2fr) 1fr 1fr 152px;
  gap: 16px;
  padding: 16px 24px;
  border-bottom: 1px solid var(--line);
}
.headings {
  background: var(--soft);
  color: var(--muted);
  font-size: 13px;
  padding-block: 12px;
  span:last-child {
    text-align: right;
  }
}
.accounts .row:hover {
  background: var(--soft);
}
.identity {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  strong {
    display: block;
    overflow-wrap: anywhere;
  }
  small {
    display: block;
    font: 12px var(--mono);
    margin-top: 4px;
    color: var(--muted);
  }
  small span {
    display: none;
  }
}
.status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--accent);
  white-space: nowrap;
}
.status::before {
  content: '';
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
}
.expired,
.danger {
  color: var(--danger);
}
.actions,
.action,
.more,
.danger {
  display: inline-flex;
  align-items: center;
}
.actions {
  justify-content: flex-end;
  gap: 12px;
}
.action,
.more {
  color: var(--accent);
  border-radius: 8px;
  justify-content: center;
  gap: 4px;
  min-height: 36px;
  padding-inline: 8px;
  font-weight: 500;
}
.more {
  width: 36px;
  color: var(--muted);
  font-size: 16px;
}
.action:hover,
.more:hover {
  color: var(--accent);
  background: var(--subtle);
}
.empty {
  min-height: 320px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  text-align: center;
  color: var(--muted);
  padding: 32px 20px;
  .el-icon {
    font-size: 28px;
  }
  h2 {
    margin-top: 4px;
    color: var(--ink);
  }
  .btn {
    margin-top: 8px;
  }
}
.platform-preview {
  display: flex;
  gap: 8px;
}
.summary {
  padding: 16px 24px;
  font-size: 13px;
}
@container (max-width: 780px) {
  .search {
    max-width: none;
  }
  .platforms {
    flex: 1 0 100%;
    justify-content: space-between;
  }
}
@container (max-width: 600px) {
  .filters {
    padding: 12px;
  }
  .platforms button {
    flex: 1;
    padding: 8px 4px;
    font-size: 13px;
    gap: 4px;
  }
  .headings,
  .platform {
    display: none;
  }
  .identity small span {
    display: inline;
  }
  .accounts .row {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 8px;
    padding: 16px;
  }
  .actions {
    grid-column: 1 / -1;
    gap: 8px;
  }
  .more,
  .action {
    background: var(--soft);
    min-height: 40px;
    min-width: 40px;
    padding-inline: 12px;
  }
  .summary {
    padding: 16px;
  }
}
@container (max-width: 400px) {
  .platforms button {
    flex-direction: column;
  }
}
</style>
