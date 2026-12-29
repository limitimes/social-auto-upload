<template>
  <el-dialog
    v-model="open"
    title="上传素材"
    width="560px"
    :close-on-click-modal="false"
    :show-close="!busy"
    :close-on-press-escape="!busy"
    @closed="reset"
  >
    <input type="file" ref="picker" multiple hidden @change="pick" />
    <button
      class="drop-zone"
      :class="{ over }"
      :disabled="busy"
      @click="picker.click()"
      @dragover.prevent="over = true"
      @dragleave="over = false"
      @drop.prevent="drop"
    >
      <el-icon><UploadFilled /></el-icon><b>选择文件，或拖到这里</b
      ><span>支持多选 · 每次请求上限 160 MB</span>
    </button>
    <div class="queue" aria-live="polite">
      <div v-for="(item, i) in items" :key="item.key" class="row">
        <div>
          <b class="ellipsis" :title="item.file.name">{{ item.file.name }}</b
          ><small :class="item.error ? 'bad' : 'muted'">{{
            item.error || (item.done ? '已上传' : `${(item.file.size / 1048576).toFixed(2)} MB`)
          }}</small>
          <el-progress
            v-if="item.progress && !item.done && !item.error"
            :percentage="item.progress"
            :stroke-width="4"
          />
        </div>
        <button
          v-if="!busy && !item.done"
          class="icon-btn"
          aria-label="移出上传列表"
          @click="items.splice(i, 1)"
        >
          <el-icon><Close /></el-icon>
        </button>
        <el-icon v-if="item.done" color="var(--accent)"><CircleCheckFilled /></el-icon>
      </div>
    </div>
    <label v-if="items.length === 1 && !items[0].done" class="alias"
      >素材名称（可选，不含扩展名）<el-input
        v-model="alias"
        :maxlength="100"
        :disabled="busy"
        placeholder="默认使用原文件名"
    /></label>
    <template #footer
      ><button class="btn" :disabled="busy" @click="open = false">关闭</button>
      <button class="btn primary" :disabled="busy || !pending" @click="submit">
        {{ busy ? '上传中…' : pending ? `上传 ${pending} 个文件` : '开始上传' }}
      </button></template
    >
  </el-dialog>
</template>
<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { materialApi } from '@/api/material'
import { useStudio } from '@/stores/studio'

const open = defineModel({ type: Boolean, default: false })
const emit = defineEmits(['uploaded'])
const studio = useStudio(),
  picker = ref(),
  items = ref([]),
  busy = ref(false),
  over = ref(false),
  alias = ref('')
const pending = computed(() => items.value.filter((i) => !i.done && !i.invalid).length)
watch(
  () => items.value.length,
  () => {
    if (items.value.length !== 1) alias.value = ''
  }
)
function reset() {
  items.value = []
  alias.value = ''
  over.value = false
}
function drop(event) {
  over.value = false
  add(event.dataTransfer.files)
}
function pick(event) {
  add(event.target.files)
  event.target.value = ''
}
function add(files) {
  if (busy.value) return
  for (const file of files) {
    const key = `${file.name}:${file.size}:${file.lastModified}`
    if (items.value.some((i) => i.key === key)) continue
    const error = !file.size ? '空文件无法上传' : file.size >= 160 * 1048576 ? '超过 160 MB 限制' : ''
    items.value.push({ key, file, progress: 0, done: false, invalid: !!error, error })
  }
}
function stage(files) {
  add(files)
  open.value = true
}
defineExpose({ stage })
async function submit() {
  if (busy.value || !pending.value) return
  busy.value = true
  const paths = []
  try {
    for (const item of items.value) {
      if (item.done || item.invalid) continue
      item.error = ''
      item.progress = 0
      const form = new FormData()
      form.append('file', item.file)
      if (items.value.length === 1 && alias.value.trim()) form.append('filename', alias.value.trim())
      try {
        const result = await materialApi.uploadMaterial(form, (e) => {
          if (e.total) item.progress = Math.min(99, Math.round((100 * e.loaded) / e.total))
        })
        paths.push(result.data.filepath)
        item.done = true
      } catch (err) {
        item.error = err.message
      }
    }
    if (paths.length) {
      await studio.refresh()
      const uploaded = paths.map((path) => studio.files.find((f) => f.file_path === path)).filter(Boolean)
      if (uploaded.length) emit('uploaded', uploaded)
      if (uploaded.length !== paths.length) ElMessage.warning('已收到上传响应，请刷新素材库核对，勿重复上传')
      else ElMessage.success(`${paths.length} 个文件已存入素材库`)
    }
    if (items.value.every((i) => i.done)) open.value = false
  } finally {
    busy.value = false
  }
}
</script>
<style scoped>
.drop-zone {
  background: var(--soft);
  border: 1px dashed #a9bcb4;
  border-radius: 12px;
  display: flex;
  align-items: center;
  flex-direction: column;
  width: 100%;
  gap: 6px;
  padding: 28px 12px;
}
.drop-zone > * {
  pointer-events: none;
}
.drop-zone:hover,
.over {
  border-color: var(--accent);
  background: var(--subtle);
}
.drop-zone .el-icon {
  font-size: 32px;
  color: var(--accent);
}
.drop-zone span {
  font-size: 13px;
  color: var(--muted);
}
.queue {
  max-height: 32vh;
  overflow-y: auto;
}
.row {
  display: flex;
  align-items: center;
  gap: 12px;
  border-bottom: 1px solid var(--line);
  padding: 12px 4px;
}
.row > div {
  min-width: 0;
  flex: 1;
}
.row b,
.alias {
  display: block;
}
.alias {
  margin-top: 16px;
}
.alias .el-input {
  margin-top: 8px;
}
.bad {
  color: var(--danger);
}
.btn + .btn {
  margin-left: 8px;
}
</style>
