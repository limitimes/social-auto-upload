<template>
  <div class="page-head">
    <div>
      <h1>素材库</h1>
      <p>管理本机的原文件，选中视频后可直接创建发布任务。</p>
    </div>
    <button class="btn primary" @click="upload = true">
      <el-icon><Upload /></el-icon>上传素材
    </button>
  </div>
  <section
    class="panel library"
    :class="{ dragging }"
    @dragover.prevent="dragging = true"
    @dragleave.self="dragging = false"
    @drop.prevent="drop"
  >
    <div class="tools">
      <div class="filters" aria-label="素材类型">
        <button v-for="opt in filters" :key="opt.id" :aria-pressed="kind === opt.id" @click="kind = opt.id">
          {{ opt.label }} <small>{{ opt.count }}</small>
        </button>
      </div>
      <div class="toolbar controls">
        <el-input
          v-model="term"
          clearable
          prefix-icon="Search"
          placeholder="搜索文件名"
          aria-label="搜索文件名"
        />
        <el-select v-model="order" aria-label="排序方式">
          <el-option label="最新上传" value="new" /><el-option label="最早上传" value="old" /><el-option
            label="文件最大"
            value="size"
          />
        </el-select>
        <button
          class="icon-btn"
          :aria-label="grid ? '切换为列表' : '切换为网格'"
          :title="grid ? '列表视图' : '网格视图'"
          @click="grid = !grid"
        >
          <el-icon><List v-if="grid" /><Grid v-else /></el-icon>
        </button>
      </div>
    </div>
    <div v-if="studio.fileError" class="empty">
      <b>无法读取素材库</b><button class="btn" @click="studio.refresh">重新加载</button>
    </div>
    <div v-else-if="studio.loading && !studio.files.length" class="empty muted" role="status">
      正在读取素材…
    </div>
    <button v-else-if="!studio.files.length" class="empty dropzone" @click="upload = true">
      <el-icon><FolderAdd /></el-icon><b>上传第一份素材</b><span>拖入视频或图片，或点击选择文件</span
      ><small>支持多选 · 每次请求上限 160 MB</small>
    </button>
    <div v-else-if="!results.length" class="empty">
      <b>没有匹配的素材</b><button class="action-link" @click="reset">清空筛选</button>
    </div>
    <div v-else :class="grid ? 'gallery' : 'listing'">
      <article v-for="f in visible" :key="f.id">
        <button class="file" @click="preview(f)">
          <MediaThumb :file="f" /><span class="info"
            ><b class="ellipsis" :title="f.filename">{{ f.filename }}</b
            ><small>{{ kindNames[f.kind] }} · {{ f.filesize }} MB</small></span
          >
        </button>
        <time>{{ localDate(f.upload_time) }}</time>
        <div class="actions">
          <router-link v-if="f.kind === 'video'" class="action-link" :to="publishLink(f)">去发布</router-link>
          <button class="icon-btn" title="预览" :aria-label="`预览 ${f.filename}`" @click="preview(f)">
            <el-icon><View /></el-icon>
          </button>
          <a
            class="icon-btn"
            :href="mediaURL(f.file_path)"
            :download="f.filename"
            title="下载"
            :aria-label="`下载 ${f.filename}`"
            ><el-icon><Download /></el-icon
          ></a>
          <button class="icon-btn remove" title="删除" :aria-label="`删除 ${f.filename}`" @click="remove(f)">
            <el-icon><Delete /></el-icon>
          </button>
        </div>
      </article>
    </div>
    <footer v-if="results.length">
      <span>共 {{ results.length }} 项</span
      ><el-pagination
        v-if="results.length > limit"
        v-model:current-page="page"
        :total="results.length"
        :page-size="limit"
        :pager-count="5"
        layout="prev, pager, next"
        small
      />
    </footer>
    <div v-if="dragging" class="drop-hint" @dragleave="dragging = false">松开文件，加入上传列表</div>
  </section>
  <UploadDialog ref="uploader" v-model="upload" @uploaded="reset" />
  <el-dialog
    v-model="previewing"
    title="素材预览"
    width="740px"
    align-center
    destroy-on-close
    @close="current = null"
  >
    <template v-if="current">
      <div class="viewer">
        <video
          v-if="!failed && current.kind === 'video'"
          :src="mediaURL(current.file_path)"
          controls
          playsinline
          @error="failed = true"
        />
        <img
          v-else-if="!failed && current.kind === 'image'"
          :alt="current.filename"
          :src="mediaURL(current.file_path)"
          @error="failed = true"
        />
        <p v-else>当前文件无法在线预览，请下载后查看。</p>
      </div>
      <h3 class="filename">{{ current.filename }}</h3>
      <p class="muted">{{ current.filesize }} MB · {{ localDate(current.upload_time) }}</p>
    </template>
    <template #footer
      ><div v-if="current" class="toolbar preview-actions">
        <a class="btn" :href="mediaURL(current.file_path)" :download="current.filename">下载原文件</a>
        <router-link v-if="current.kind === 'video'" class="btn primary" :to="publishLink(current)"
          >使用此视频</router-link
        >
      </div></template
    >
  </el-dialog>
</template>
<script setup>
import { ref, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { materialApi } from '@/api/material'
import { useStudio, mediaURL, kindNames, localDate } from '@/stores/studio'
import UploadDialog from '@/components/UploadDialog.vue'
import MediaThumb from '@/components/MediaThumb.vue'
const studio = useStudio(),
  route = useRoute(),
  router = useRouter()
const upload = ref(false),
  uploader = ref(),
  dragging = ref(false),
  grid = ref(true)
const current = ref(null),
  previewing = ref(false),
  failed = ref(false)
const term = ref(''),
  kind = ref('all'),
  order = ref('new'),
  page = ref(1),
  limit = 16
const filters = computed(() =>
  Object.entries({ all: '全部', ...kindNames }).map(([id, label]) => ({
    id,
    label,
    count: studio.files.filter((f) => id === 'all' || f.kind === id).length
  }))
)
const results = computed(() => {
  const q = term.value.trim().toLowerCase()
  const files = studio.files.filter(
    (f) => (kind.value === 'all' || f.kind === kind.value) && f.filename.toLowerCase().includes(q)
  )
  if (order.value === 'old') files.reverse()
  if (order.value === 'size') files.sort((a, b) => b.filesize - a.filesize)
  return files
})
const visible = computed(() => results.value.slice((page.value - 1) * limit, page.value * limit))
watch([term, kind, order], () => {
  page.value = 1
})
watch(
  () => results.value.length,
  (n) => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(n / limit)))
  }
)
watch(
  [() => route.query.preview, () => studio.files, () => studio.loading],
  ([id, files, loading]) => {
    if (!id || loading || (!studio.syncedAt && !files.length)) return
    const file = files.find((f) => String(f.id) === id)
    if (file) preview(file)
    else ElMessage.warning('未找到该素材，请刷新后核对')
    router.replace({ path: route.path, query: { ...route.query, preview: undefined } })
  },
  { immediate: true }
)
function reset() {
  kind.value = 'all'
  term.value = ''
  page.value = 1
  order.value = 'new'
}
function publishLink(f) {
  return `/publish-center?material=${f.id}`
}
function drop(event) {
  dragging.value = false
  uploader.value.stage(event.dataTransfer.files)
}
function preview(f) {
  current.value = f
  failed.value = false
  previewing.value = true
}
async function remove(file) {
  try {
    await ElMessageBox.confirm(
      `将删除本地原文件「${file.filename}」及其记录。删除后无法撤销。`,
      '删除素材？',
      {
        type: 'warning',
        confirmButtonText: '删除素材',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger'
      }
    )
    await materialApi.deleteMaterial(file.id)
    await studio.refresh()
    ElMessage.success('素材记录已删除')
  } catch (err) {
    if (err instanceof Error) ElMessage.error(err.message)
  }
}
</script>
<style scoped>
.library {
  position: relative;
  padding: 0 24px;
  overflow: hidden;
}
.tools,
.actions,
footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.tools {
  padding: 20px 0;
  border-bottom: 1px solid var(--line);
}
.filters {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.filters button {
  color: var(--muted);
  padding: 6px 10px;
  border-radius: 8px;
}
.filters button:hover {
  background: var(--soft);
}
.filters button[aria-pressed='true'] {
  color: var(--accent);
  background: var(--subtle);
  font-weight: 600;
}
.controls .el-input {
  width: 210px;
}
.controls .el-select {
  width: 120px;
}
.controls .icon-btn,
.actions .icon-btn {
  font-size: 17px;
}
.actions {
  gap: 0;
  flex-wrap: nowrap;
}
.remove:hover {
  color: var(--danger);
}
.actions .action-link {
  margin-right: 6px;
}
.empty,
.drop-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  flex-direction: column;
  min-height: 300px;
  color: var(--muted);
  text-align: center;
}
.dropzone {
  width: 100%;
  border: 1px dashed #acc2b8;
  background: #f9fbfa;
  border-radius: 12px;
  margin: 24px 0;
  padding: 24px;
}
.dropzone:hover {
  background: var(--subtle);
}
.dropzone > * {
  pointer-events: none;
}
.dropzone .el-icon {
  color: var(--accent);
  font-size: 40px;
}
.empty b {
  color: var(--ink);
  font-size: 17px;
}
.drop-hint {
  position: absolute;
  inset: 6px;
  background: #e5f4edf7;
  border: 2px dashed var(--accent);
  color: var(--accent);
  font-size: 18px;
  z-index: 3;
  min-height: 0;
  border-radius: 12px;
}
.file {
  min-width: 0;
  display: flex;
  gap: 12px;
  align-items: center;
  text-align: left;
}
.file:hover b {
  color: var(--accent);
}
.file b {
  display: block;
}
.info {
  min-width: 0;
  flex: 1;
}
.file small,
time,
footer {
  color: var(--muted);
  font-size: 12px;
}
.gallery {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 230px), 1fr));
  gap: 20px;
  padding: 24px 0;
}
.gallery article {
  min-width: 0;
  border-radius: 12px;
  border: 1px solid var(--line);
  overflow: hidden;
}
.gallery .file {
  display: block;
  width: 100%;
}
.gallery .thumb {
  width: 100%;
  border-radius: 0;
  aspect-ratio: 16/9;
  font-size: 32px;
}
.gallery .info {
  display: block;
  padding: 10px 14px 0;
}
.gallery time {
  display: block;
  padding: 2px 14px 12px;
}
.gallery .actions {
  border-top: 1px solid var(--line);
  justify-content: flex-end;
  padding: 4px 8px;
}
.gallery .action-link {
  margin: 0 auto 0 6px;
}
.listing article {
  display: flex;
  align-items: center;
  padding: 16px 0;
  gap: 20px;
}
.listing article + article,
footer {
  border-top: 1px solid var(--line);
}
.listing .file {
  flex: 1;
}
.listing time {
  white-space: nowrap;
}
footer {
  padding: 16px 0;
}
.viewer {
  background: #18221e;
  border-radius: 10px;
  min-height: 180px;
  display: grid;
  place-items: center;
  color: white;
  overflow: hidden;
}
.viewer img,
.viewer video {
  max-width: 100%;
  max-height: 52vh;
}
.filename {
  margin-top: 16px;
  overflow-wrap: anywhere;
}
.preview-actions {
  justify-content: flex-end;
}
@media (max-width: 980px) {
  .listing time {
    display: none;
  }
  .controls {
    flex: 1;
    min-width: min(100%, 310px);
  }
  .controls .el-input {
    flex: 1;
    min-width: 100px;
  }
}
@media (max-width: 620px) {
  .library {
    padding: 0 12px;
  }
  .tools {
    padding: 12px 0;
  }
  .listing article {
    flex-wrap: wrap;
    gap: 4px;
  }
  .listing .file {
    flex-basis: 100%;
  }
  .actions {
    margin-left: auto;
  }
  .filters button {
    font-size: 13px;
    padding: 6px;
  }
  .controls .el-select {
    width: 108px;
  }
  .gallery {
    padding: 16px 0;
    gap: 14px;
  }
  .listing .file .thumb {
    width: 56px;
  }
}
</style>
