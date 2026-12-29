<template>
  <section class="home">
    <div class="page-head">
      <div>
        <h1>工作台</h1>
        <p>{{ today }} · {{ hint }}</p>
      </div>
      <div class="toolbar">
        <button class="btn" @click="upload = true">
          <el-icon><Upload /></el-icon>上传素材
        </button>
        <router-link class="btn primary" to="/publish-center"
          ><el-icon><Plus /></el-icon>新建发布</router-link
        >
      </div>
    </div>
    <section class="panel summary" aria-label="工作空间概览">
      <router-link v-for="m in metrics" :key="m.label" :to="m.to">
        <span
          >{{ m.label }}<el-icon><TopRight /></el-icon
        ></span>
        <strong
          >{{ m.offline ? '—' : m.value }}<small v-if="!m.offline && m.unit">{{ m.unit }}</small></strong
        >
        <p class="muted">{{ m.offline ? '暂时无法读取' : m.note }}</p>
      </router-link>
    </section>
    <div class="home-grid">
      <section class="panel media-panel">
        <header>
          <h2>最近素材</h2>
          <router-link to="/material-management" class="action-link"
            >全部素材<el-icon><ArrowRight /></el-icon
          ></router-link>
        </header>
        <div v-if="studio.fileError" class="drop-area muted">素材库暂不可用，请重试同步</div>
        <div v-else-if="!studio.files.length && studio.loading" class="drop-area muted">正在读取素材…</div>
        <button
          v-else-if="!studio.files.length"
          class="drop-area"
          :class="{ over }"
          @click="upload = true"
          @dragover.prevent="over = true"
          @dragleave="over = false"
          @drop.prevent="drop"
        >
          <svg width="140" height="100" viewBox="0 0 140 100" aria-hidden="true">
            <ellipse cx="70" cy="89" rx="51" ry="5" fill="#ddebe4" />
            <g transform="rotate(-13 50 50)">
              <rect x="16" y="14" width="71" height="59" rx="8" fill="#b9ddd1" stroke="#79bfa9" />
              <path d="M26 58 42 40l9 10 10-7 15 15Z" fill="#6fad99" />
              <circle cx="63" cy="31" r="6" fill="#fff" />
            </g>
            <g transform="rotate(8 83 50)">
              <rect x="42" y="16" width="82" height="62" rx="10" fill="white" stroke="#b7c9c3" />
              <rect x="47" y="21" width="72" height="52" rx="7" fill="#12584c" />
              <path d="m78 36 17 11-17 11z" fill="#fafdfb" />
              <path d="M55 66h56" stroke="#679e90" stroke-width="2" />
              <path d="M55 66h24" stroke="#92efc4" stroke-width="2" />
            </g>
            <path d="M12 52q0-4 5-4h36l8 8h64l-7 27q-1 5-7 5H25q-5 0-6-5Z" fill="#e2f4ec" stroke="#87b8a8" />
            <path
              d="M70 78V64m-6 6 6-6 6 6"
              fill="none"
              stroke="#007461"
              stroke-width="2.5"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
          <b>把第一份素材拖到这里</b><span>也可以<span class="pick">选择本地文件</span>，支持视频和图片</span>
        </button>
        <div v-else class="recent-list">
          <router-link
            v-for="f in studio.files.slice(0, 4)"
            :key="f.id"
            :to="`/material-management?preview=${f.id}`"
          >
            <MediaThumb :file="f" />
            <div class="ellipsis">
              <b>{{ f.filename }}</b
              ><small>{{ kindNames[f.kind] }} · {{ f.filesize }} MB</small>
            </div>
            <time>{{ localDate(f.upload_time) }}</time
            ><el-icon><ArrowRight /></el-icon>
          </router-link>
        </div>
      </section>
      <section class="panel channels">
        <header>
          <h2>平台账号</h2>
          <router-link class="action-link" to="/account-management"
            >管理账号<el-icon><ArrowRight /></el-icon
          ></router-link>
        </header>
        <div v-for="p in channelStats" class="channel" :key="p.id">
          <PlatformMark :type="p.id" />
          <div>
            <b>{{ p.name }}</b
            ><small>{{
              accountsUnknown ? '—' : p.total ? `${p.online} / ${p.total} 个可用` : '未接入'
            }}</small>
          </div>
          <router-link
            :aria-label="`${p.total ? '查看' : '添加'}${p.name}账号`"
            :to="`/account-management?${p.total ? 'platform' : 'add'}=${p.id}`"
            :class="p.total ? 'inspect' : 'link-account'"
          >
            <template v-if="p.total"
              ><i v-if="p.online" class="online-dot" />{{ p.online ? '已接入' : '需检查'
              }}<el-icon><ArrowRight /></el-icon
            ></template>
            <template v-else
              ><el-icon><Plus /></el-icon>接入</template
            >
          </router-link>
        </div>
      </section>
    </div>
    <section class="panel dev-line">
      <div class="code-mark" aria-hidden="true">&lt;/&gt;</div>
      <div>
        <h2>让 AI Agent 接入工作台</h2>
        <p class="muted">复制接入指南，或使用 OpenAPI 查看请求参数与返回示例。</p>
      </div>
      <router-link class="btn" to="/api-docs"
        >查看 API 文档<el-icon><Right /></el-icon
      ></router-link>
    </section>
    <UploadDialog ref="uploader" v-model="upload" />
  </section>
</template>
<script setup>
import { ref, computed } from 'vue'
import { useStudio, platforms, localDate, kindNames } from '@/stores/studio'
import PlatformMark from '@/components/PlatformMark.vue'
import MediaThumb from '@/components/MediaThumb.vue'
import UploadDialog from '@/components/UploadDialog.vue'
const studio = useStudio(),
  upload = ref(false),
  over = ref(false),
  uploader = ref()
const today = new Date().toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' })
const accountsUnknown = computed(() => !!studio.accountError || (!studio.syncedAt && studio.loading))
const channelStats = computed(() =>
  platforms.map((p) => {
    const rows = studio.accounts.filter((a) => a.type === p.id)
    return { ...p, total: rows.length, online: rows.filter((a) => a.status === 1).length }
  })
)
const hint = computed(() => {
  if (studio.accountError || studio.fileError) return '请检查工作空间连接'
  if (studio.loading) return '正在同步本地数据'
  if (!studio.accounts.length) return '接入第一个账号，开始准备发布'
  if (!studio.connected.length) return '请先检查账号登录状态'
  if (!studio.videos.length) return '账号已就绪，上传视频后即可创建发布任务'
  return `${studio.connected.length} 个账号可用，${studio.videos.length} 个视频可选`
})
const metrics = computed(() => {
  const account = '/account-management',
    media = '/material-management'
  const total = studio.files.reduce((n, f) => n + Number(f.filesize || 0), 0)
  const offline = !!studio.fileError || (!studio.syncedAt && studio.loading)
  return [
    {
      label: '可用账号',
      value: studio.connected.length,
      note: `共 ${studio.accounts.length} 个账号 · 上次记录`,
      to: account,
      offline: accountsUnknown.value
    },
    {
      label: '已接入平台',
      value: channelStats.value.filter((p) => p.total).length,
      unit: '/ 4',
      note: '按已添加账号统计',
      to: account,
      offline: accountsUnknown.value
    },
    {
      label: '素材总数',
      value: studio.files.length,
      note: `${studio.videos.length} 个视频 · ${studio.files.filter((f) => f.kind === 'image').length} 张图片`,
      to: media,
      offline
    },
    {
      label: '素材占用',
      value: total >= 1024 ? (total / 1024).toFixed(2) : Number(total.toFixed(2)),
      unit: total >= 1024 ? 'GB' : 'MB',
      note: '本地素材库',
      to: media,
      offline
    }
  ]
})
function drop(event) {
  over.value = false
  uploader.value.stage(event.dataTransfer.files)
}
</script>
<style scoped>
.home {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 20px;
}
.home .page-head {
  margin-bottom: 4px;
}
.summary {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  padding: 24px 0;
}
.summary a {
  display: grid;
  gap: 6px;
  padding: 0 clamp(18px, 2vw, 32px);
  border-left: 1px solid var(--line);
  min-width: 0;
}
.summary a:first-child {
  border: 0;
}
.summary span,
.summary p {
  color: var(--muted);
  font-size: 13px;
}
.summary span {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 14px;
}
.summary strong {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 32px;
  line-height: 1.3;
}
.summary small {
  color: var(--muted);
  font-size: 14px;
  font-weight: 400;
}
.summary a:hover span,
.recent-list a:hover b {
  color: var(--accent);
}
.home-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.7fr) minmax(310px, 1fr);
  gap: 20px;
}
.home-grid section {
  padding: 22px 24px 12px;
  display: flex;
  flex-direction: column;
}
.home-grid header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.channel,
.recent-list a {
  display: flex;
  gap: 12px;
  align-items: center;
  min-height: 68px;
  flex: 1;
}
.channel + .channel,
.recent-list a + a {
  border-top: 1px solid var(--line);
}
.channel small,
.recent-list small {
  display: block;
  color: var(--muted);
}
.channel a {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
}
.channel a:hover {
  color: var(--accent);
}
.inspect {
  color: var(--muted);
}
.inspect i {
  margin-right: 1px;
}
.link-account {
  color: var(--accent);
  padding: 4px 10px;
  border-radius: 7px;
  background: var(--soft);
}
.drop-area {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: 4px;
  border: 1px dashed #bbcfc6;
  background: #f9fbfa;
  border-radius: 12px;
  margin: 8px 0 12px;
  min-height: 220px;
  flex: 1;
  padding: 20px;
  transition: background 0.15s;
}
.drop-area > * {
  pointer-events: none;
}
.drop-area svg {
  margin-bottom: 8px;
}
.drop-area:hover,
.drop-area.over {
  background: var(--subtle);
  border-color: var(--accent);
}
.drop-area b {
  font-size: 16px;
}
.drop-area > span {
  color: var(--muted);
  font-size: 13px;
}
.pick {
  margin-left: 4px;
  color: var(--accent);
  font-weight: 600;
}
.recent-list a {
  min-height: 72px;
}
.recent-list time {
  white-space: nowrap;
  margin-left: auto;
  font-size: 12px;
  color: var(--muted);
}
.recent-list .el-icon {
  color: var(--muted);
}
.recent-list b {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
}
.dev-line {
  display: flex;
  gap: 16px;
  align-items: center;
  padding: 20px 24px;
}
.dev-line h2 {
  font-size: 16px;
}
.dev-line p {
  font-size: 13px;
  margin-top: 4px;
}
.dev-line a {
  margin-left: auto;
}
.code-mark {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  border-radius: 12px;
  font: 600 18px var(--mono);
  background: #163a33;
  color: #a8f2d3;
  flex-shrink: 0;
}
@media (max-width: 1100px) {
  .home-grid {
    grid-template-columns: minmax(0, 1.4fr) minmax(272px, 1fr);
  }
  .home-grid section {
    padding: 18px 16px 8px;
  }
  .recent-list time {
    display: none;
  }
  .recent-list .el-icon {
    margin-left: auto;
  }
}
@media (max-width: 960px) and (min-width: 861px), (max-width: 710px) {
  .home-grid {
    grid-template-columns: 1fr;
  }
  .summary {
    grid-template-columns: repeat(2, 1fr);
    row-gap: 18px;
    padding: 16px 0;
  }
  .summary a:nth-child(3) {
    border-left: 0;
  }
  .summary strong {
    font-size: 26px;
  }
  .summary span {
    font-size: 13px;
  }
  .summary p {
    font-size: 12px;
  }
  .dev-line {
    padding: 16px;
    flex-wrap: wrap;
  }
  .dev-line > div:nth-child(2) {
    flex: 1;
    min-width: 160px;
  }
  .dev-line a {
    margin: 0;
    width: 100%;
  }
  .home,
  .home-grid {
    gap: 14px;
  }
  .drop-area {
    padding: 12px;
  }
}
</style>
