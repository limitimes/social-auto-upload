<template>
  <div class="shell" :class="{ compact, expanded: mobile }" @keydown.esc="mobile = false">
    <button v-if="mobile" class="scrim" aria-label="收起导航" @click="mobile = false" />
    <aside id="sidenav" class="sidenav">
      <router-link class="brand" to="/" aria-label="SAU 工作台" @click="mobile = false">
        <img src="/sau.svg" alt="" width="36" height="36" />
        <strong>SAU</strong><span>自媒体运营</span>
      </router-link>
      <nav aria-label="主导航">
        <template v-for="(item, index) in pages" :key="item.path">
          <div v-if="index === 0 || index === 4" class="nav-label">
            {{ index ? '开发与帮助' : '工作空间' }}
          </div>
          <router-link :to="item.path" :title="item.meta.label" @click="mobile = false">
            <el-icon><component :is="item.meta.icon" /></el-icon><span>{{ item.meta.label }}</span>
            <small v-if="item.name === 'ApiDocs'">Agent</small>
          </router-link>
        </template>
      </nav>
      <div class="side-bottom">
        <div class="local-state" :class="{ offline: failed }" :title="stateText">
          <el-icon><Monitor /></el-icon>
          <div>
            <b>本地工作空间</b><span><i />{{ stateText }}</span>
          </div>
        </div>
      </div>
    </aside>
    <div class="desk">
      <header class="topbar">
        <button class="icon-btn" aria-label="切换导航" aria-controls="sidenav" @click="toggleNav">
          <el-icon><Expand v-if="compact || narrow" /><Fold v-else /></el-icon>
        </button>
        <span class="separator" />
        <router-link class="crumb" to="/">SAU</router-link><el-icon class="trail"><ArrowRight /></el-icon
        ><b>{{ route.meta.label }}</b>
        <div class="right-tools">
          <button class="search-trigger" aria-label="搜索工作空间" @click="openSearch">
            <el-icon><Search /></el-icon><span>搜索工作空间</span><kbd>Ctrl K</kbd>
          </button>
          <button
            class="icon-btn"
            :disabled="studio.loading"
            title="刷新账号和素材"
            aria-label="刷新账号和素材"
            @click="reload"
          >
            <el-icon :class="{ 'is-loading': studio.loading }"><Refresh /></el-icon>
          </button>
        </div>
      </header>
      <main class="workspace">
        <div v-if="failed" class="outage" role="alert">
          <span
            >未能同步{{
              [studio.accountError && '账号', studio.fileError && '素材'].filter(Boolean).join('和')
            }}，当前数据可能不是最新的。{{ studio.accountError || studio.fileError }}</span
          >
          <button class="btn" :disabled="studio.loading" @click="studio.refresh">重试</button>
        </div>
        <router-view v-slot="{ Component }"><component :is="Component" /></router-view>
      </main>
    </div>
    <el-dialog
      v-model="searching"
      title="搜索工作空间"
      width="560px"
      align-center
      @opened="searchField?.focus()"
      @closed="term = ''"
    >
      <el-input
        ref="searchField"
        v-model="term"
        clearable
        size="large"
        prefix-icon="Search"
        placeholder="搜索页面、平台、账号或文件名"
        @keydown.enter.prevent="choose(results[0])"
      />
      <div class="search-results">
        <button v-for="item in results" :key="item.to" @click="choose(item)">
          <el-icon><component :is="item.icon" /></el-icon><span>{{ item.label }}</span
          ><small>{{ item.section }}</small>
        </button>
        <p v-if="!results.length" class="muted">没有匹配项，试试平台名称或文件名。</p>
      </div>
    </el-dialog>
  </div>
</template>
<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { pages } from '@/router'
import { useStudio, platforms } from '@/stores/studio'

const studio = useStudio(),
  route = useRoute(),
  router = useRouter()
const mobile = ref(false),
  compact = ref(false),
  searching = ref(false),
  term = ref(''),
  searchField = ref()
const mq = window.matchMedia('(max-width: 860px)')
const narrow = ref(mq.matches)
const failed = computed(() => Boolean(studio.accountError || studio.fileError))
const stateText = computed(() =>
  studio.loading ? '正在同步' : failed.value ? '同步异常' : studio.syncedAt ? '服务已连接' : '正在连接'
)
const results = computed(() => {
  const words = term.value.trim().toLowerCase()
  const list = pages.map((p) => ({
    to: p.path,
    label: p.meta.label,
    icon: p.meta.icon,
    section: p.name === 'ApiDocs' ? 'Agent · OpenAPI' : '页面'
  }))
  if (words) {
    for (const p of platforms)
      list.push({
        to: `/account-management?platform=${p.id}`,
        label: p.name,
        section: '平台',
        icon: 'Connection'
      })
    for (const a of studio.accounts)
      list.push({
        to: `/account-management?platform=${a.type}&focus=${a.id}`,
        label: `${a.name} · ${a.platform}`,
        section: '账号',
        icon: 'User'
      })
    for (const f of studio.files)
      list.push({
        to: `/material-management?preview=${f.id}`,
        label: f.filename,
        section: '素材',
        icon: 'Files'
      })
  }
  return list.filter((i) => `${i.label} ${i.section}`.toLowerCase().includes(words)).slice(0, 25)
})
function choose(item) {
  if (item) {
    searching.value = false
    router.push(item.to)
  }
}
function openSearch() {
  searching.value = true
}
function keydown(event) {
  if (
    (event.ctrlKey || event.metaKey) &&
    event.key.toLowerCase() === 'k' &&
    !document.querySelector('.el-overlay:not([style*="display: none"])')
  ) {
    event.preventDefault()
    openSearch()
  }
  if (event.key === 'Escape') mobile.value = false
}
function resize() {
  narrow.value = mq.matches
  mobile.value = false
}
function toggleNav() {
  if (narrow.value) mobile.value = !mobile.value
  else compact.value = !compact.value
}
async function reload() {
  await studio.refresh()
  if (!failed.value) ElMessage.success('账号和素材已同步')
}
onMounted(() => {
  studio.refresh()
  mq.addEventListener('change', resize)
  window.addEventListener('keydown', keydown)
})
onBeforeUnmount(() => {
  mq.removeEventListener('change', resize)
  window.removeEventListener('keydown', keydown)
})
</script>
