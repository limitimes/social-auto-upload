<template>
  <div class="publish-center">
    <header class="page-head">
      <div>
        <h1>发布中心</h1>
        <p>每个任务对应一个平台，可为多个账号安排同一组视频。</p>
      </div>
      <div class="toolbar">
        <button class="btn" @click="addTask()">
          <el-icon><Plus /></el-icon>新建任务
        </button>
        <button
          v-if="tasks.length > 1"
          class="btn"
          :disabled="!pending.length || busy"
          @click="review(pending)"
        >
          批量核对（{{ pending.length }}）
        </button>
      </div>
    </header>
    <div class="tabs" aria-label="发布任务">
      <div v-for="item in tasks" :key="item.id" :class="['tab', { active: current.id === item.id }]">
        <button
          :aria-pressed="current.id === item.id"
          :title="item.title || `任务 ${item.id}`"
          @click="activeId = item.id"
        >
          <PlatformMark :type="item.type" /><span class="ellipsis"
            >任务 {{ item.id }}{{ item.title ? ` · ${item.title}` : '' }}</span
          >
          <small v-if="item.state" :class="item.state">{{ states[item.state] }}</small>
        </button>
        <button :aria-label="`移除任务 ${item.id}`" class="close" @click="removeTask(item)">
          <el-icon><Close /></el-icon>
        </button>
      </div>
    </div>
    <div v-if="current.state" class="panel receipt" role="status">
      <div>
        <b :class="current.state">{{ states[current.state] }}</b> · {{ current.detail }}
        <p class="muted">请先到平台核实，避免重复发布。已有提交记录的任务不会加入批量提交。</p>
      </div>
      <button class="btn" :disabled="busy" @click="reopen">重新编辑</button>
    </div>
    <div class="layout">
      <div class="panel editor" :key="current.id" :inert="busy || !!current.state">
        <section>
          <div class="between">
            <h2>平台与账号</h2>
            <router-link class="action-link" to="/account-management"
              >管理账号<el-icon><ArrowRight /></el-icon
            ></router-link>
          </div>
          <div class="platforms" role="group" aria-label="选择平台">
            <button
              v-for="p in platforms"
              :key="p.id"
              :aria-pressed="p.id === current.type"
              @click="selectPlatform(p.id)"
            >
              <PlatformMark :type="p.id" />{{ p.name }}
            </button>
          </div>
          <el-select
            v-model="current.accounts"
            multiple
            filterable
            clearable
            :reserve-keyword="false"
            :loading="studio.loading"
            aria-label="发布账号"
            placeholder="选择一个或多个账号"
            no-data-text="该平台暂无账号"
          >
            <el-option
              v-for="a in platformAccounts"
              :key="a.id"
              :value="a.id"
              :disabled="!available(a) && !current.accounts.includes(a.id)"
              :label="`${a.name} · #${a.id}${available(a) ? '' : '（不可用）'}`"
            />
          </el-select>
          <p v-if="!studio.loading && !platformAccounts.some(available)" class="note">
            {{
              platformAccounts.length ? '该平台的账号已失效，请重新登录。' : '还没有该平台的账号，请先添加。'
            }}
          </p>
        </section>
        <section>
          <div class="between">
            <h2>
              视频素材 <small class="muted">{{ current.videos.length }} 条</small>
            </h2>
            <button class="action-link" @click="upload('video')">
              <el-icon><Upload /></el-icon>本地上传
            </button>
          </div>
          <el-select
            v-model="current.videos"
            multiple
            clearable
            filterable
            collapse-tags
            :reserve-keyword="false"
            :loading="studio.loading"
            placeholder="从素材库多选视频，按选择顺序发布"
            aria-label="选择视频素材"
            no-data-text="暂无可发布的视频，请先上传"
          >
            <el-option v-for="f in videos" :key="f.id" :label="fileLabel(f)" :value="f.id" />
          </el-select>
          <div v-for="(id, index) in current.videos" :key="id" class="video-row">
            <span class="index">{{ index + 1 }}</span>
            <div class="file">
              <template v-if="videoMap.has(id)">
                <a
                  :href="mediaURL(videoMap.get(id).file_path)"
                  target="_blank"
                  rel="noopener"
                  class="ellipsis"
                  :title="fileLabel(videoMap.get(id))"
                  >{{ videoMap.get(id).filename }}</a
                >
                <small class="muted"
                  >#{{ id }} · {{ videoMap.get(id).filesize }} MB<span v-if="current.mode === 'scheduled'">
                    · {{ slotLabel(current, index) }}</span
                  ></small
                >
              </template>
              <span v-else class="unknown">素材 #{{ id }} 不可用</span>
            </div>
            <button
              class="icon-btn"
              :disabled="!index"
              :aria-label="`上移视频 ${index + 1}`"
              @click="move(index, -1)"
            >
              <el-icon><ArrowUp /></el-icon>
            </button>
            <button
              class="icon-btn"
              :disabled="index === current.videos.length - 1"
              :aria-label="`下移视频 ${index + 1}`"
              @click="move(index, 1)"
            >
              <el-icon><ArrowDown /></el-icon>
            </button>
            <button
              class="icon-btn"
              :aria-label="`移除视频 ${index + 1}`"
              @click="current.videos.splice(index, 1)"
            >
              <el-icon><Close /></el-icon>
            </button>
          </div>
        </section>
        <section>
          <h2>发布文案</h2>
          <label class="field"
            >标题<el-input
              v-model="current.title"
              :maxlength="titleLimit(current)"
              show-word-limit
              placeholder="这组视频将共用同一标题"
          /></label>
          <label class="field"
            >话题（可选）<el-input
              v-model="current.topics"
              clearable
              placeholder="用空格、逗号或 # 分隔多个话题"
          /></label>
          <div class="tags">
            <button v-for="tag in tags(current)" :key="tag" @click="removeTag(tag)">
              #{{ tag }} <el-icon><Close /></el-icon>
            </button>
            <el-popover placement="bottom-start" trigger="click" :width="268">
              <template #reference
                ><button class="action-link">
                  <el-icon><Plus /></el-icon>常用话题
                </button></template
              >
              <div class="tags">
                <button
                  v-for="tag in suggestions"
                  :key="tag"
                  :disabled="tags(current).includes(tag)"
                  @click="current.topics += ` #${tag}`"
                >
                  #{{ tag }}
                </button>
              </div>
            </el-popover>
          </div>
          <details v-if="current.type === 3" class="options">
            <summary>抖音封面与商品（可选）</summary>
            <div class="between">
              <span>横版封面</span
              ><button class="action-link" @click="upload('image')">
                <el-icon><Upload /></el-icon>上传封面
              </button>
            </div>
            <div class="cover">
              <img
                v-if="imageMap.has(current.cover)"
                :src="mediaURL(imageMap.get(current.cover).file_path)"
                alt="已选封面"
              />
              <el-select
                v-model="current.cover"
                clearable
                filterable
                aria-label="横版封面"
                placeholder="从素材库选择图片"
                no-data-text="暂无可用封面"
              >
                <el-option v-for="f in images" :key="f.id" :label="fileLabel(f)" :value="f.id" />
              </el-select>
            </div>
            <label class="field"
              >商品短标题<el-input
                v-model="current.productTitle"
                :maxlength="10"
                show-word-limit
                placeholder="与商品链接一同填写"
            /></label>
            <label class="field"
              >商品链接<el-input v-model="current.productLink" clearable placeholder="https://"
            /></label>
          </details>
        </section>
        <section>
          <h2>发布时间</h2>
          <el-radio-group v-model="current.mode" aria-label="发布方式">
            <el-radio value="immediate">立即发布</el-radio>
            <el-radio value="scheduled">定时发布</el-radio>
            <el-radio v-if="current.type === 2" value="draft">仅保存草稿</el-radio>
          </el-radio-group>
          <template v-if="current.mode === 'scheduled'">
            <div class="timing">
              <label class="field"
                >开始日期<el-select v-model="current.startDays"
                  ><el-option label="明天" :value="0" /><el-option label="后天" :value="1" /></el-select
              ></label>
              <label class="field"
                >每日时段（每天 {{ current.hours.length }} 条）
                <el-select
                  v-model="current.hours"
                  multiple
                  placeholder="选择整点"
                  @change="current.hours.sort((a, b) => a - b)"
                >
                  <el-option v-for="h in 24" :key="h" :label="hourLabel(h - 1)" :value="h - 1" />
                </el-select>
              </label>
            </div>
            <p class="note">按本地服务时间从早到晚排期，超出当天时段的顺延至次日。需提前超过 2 小时。</p>
          </template>
          <p v-if="current.mode === 'draft'" class="note">仅提交至视频号草稿箱，不直接发表。</p>
        </section>
      </div>
      <aside class="panel summary">
        <div class="between">
          <h2>任务核对</h2>
          <small class="muted">任务 {{ current.id }}</small>
        </div>
        <div class="count">
          <strong>{{ count(current) }}</strong> 条{{ current.mode === 'draft' ? '草稿' : '发布' }}
          <p>{{ current.videos.length }} 条视频 × {{ current.accounts.length }} 个账号</p>
        </div>
        <dl>
          <dt>平台</dt>
          <dd>{{ platformName(current.type) }}</dd>
          <dt>账号</dt>
          <dd>{{ accountNames(current) || '待选择' }}</dd>
          <dt>时间</dt>
          <dd>{{ timeLabel(current) }}</dd>
          <template v-if="current.type === 3 && current.cover"
            ><dt>封面</dt>
            <dd>{{ imageMap.get(current.cover)?.filename || '不可用' }}</dd></template
          >
          <template v-if="current.type === 3 && current.productTitle"
            ><dt>商品</dt>
            <dd>{{ current.productTitle }}</dd></template
          >
        </dl>
        <p v-if="notice[current.type]" class="note">{{ notice[current.type] }}</p>
        <p v-if="!current.state" class="check" aria-live="polite">
          <el-icon><InfoFilled v-if="problem" /><CircleCheckFilled v-else /></el-icon
          >{{ problem || '必填项已齐，可核对明细' }}
        </p>
        <button
          class="btn primary"
          :disabled="busy || !!current.state || !!problem"
          @click="review([current])"
        >
          <el-icon><Promotion /></el-icon
          >{{ current.state ? states[current.state] : current.mode === 'draft' ? '核对草稿' : '核对并发布' }}
        </button>
        <button class="btn" :disabled="busy" @click="addTask(current)">
          <el-icon><CopyDocument /></el-icon>复制为新任务
        </button>
        <p class="note">
          {{ storageError ? '浏览器暂存不可用，请勿离开此页。' : '编辑内容暂存在当前浏览器标签页。' }}
        </p>
      </aside>
    </div>
    <UploadDialog v-model="showUpload" @uploaded="onUploaded" />
    <el-dialog
      v-model="dialog"
      :title="busy ? '正在提交' : '提交前核对'"
      width="640px"
      align-center
      :show-close="!busy"
      :close-on-click-modal="false"
      :close-on-press-escape="!busy"
    >
      <p>
        {{ queue.length }} 个任务，共 {{ total }} 条操作。{{
          busy ? '请保持页面开启，等待服务返回。' : '将依次提交，遇到异常即停止。请确认以下账号、内容和时间。'
        }}
      </p>
      <div class="reviews">
        <article v-for="item in queue" :key="item.id">
          <div class="between">
            <b>任务 {{ item.id }} · {{ item.platform }} · {{ item.timing }}</b
            ><b>{{ item.amount }} 条</b>
          </div>
          <p>账号：{{ item.accounts }}</p>
          <p>
            标题：{{ item.data.title }}
            <span class="muted">{{ item.data.tags.map((tag) => `#${tag}`).join(' ') }}</span>
          </p>
          <p v-if="item.cover">横版封面：{{ item.cover }}</p>
          <p v-if="item.data.productTitle">
            商品：{{ item.data.productTitle }} · {{ item.data.productLink }}
          </p>
          <ol>
            <li v-for="video in item.files" :key="video">{{ video }}</li>
          </ol>
          <p v-if="notice[item.data.type]" class="note">{{ notice[item.data.type] }}</p>
        </article>
      </div>
      <template #footer>
        <div v-if="busy" class="between">
          <span role="status">正在处理第 {{ progress }} / {{ queue.length }} 个任务</span>
          <button v-if="progress < queue.length" class="btn" :disabled="stop" @click="stop = true">
            {{ stop ? '已取消后续任务' : '取消后续任务' }}
          </button>
        </div>
        <div v-else class="toolbar actions">
          <button class="btn" @click="dialog = false">返回编辑</button
          ><button class="btn primary" @click="submit">确认提交 {{ total }} 条</button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useStudio, platforms, mediaURL } from '@/stores/studio'
import { http } from '@/utils/request'
import UploadDialog from '@/components/UploadDialog.vue'
import PlatformMark from '@/components/PlatformMark.vue'

const studio = useStudio(),
  route = useRoute(),
  router = useRouter()
const states = { sent: '已提交', unknown: '待核实', running: '提交中' }
const notice = {
  1: '小红书上传器会尝试选择「来源转载」。',
  2: '视频号上传器会尝试标注「含 AI 生成内容」，并自动生成短标题。'
}
const suggestions =
  '游戏 电影 音乐 美食 旅行 文化 科技 生活 娱乐 体育 教育 艺术 健康 时尚 美妆 摄影 宠物 汽车'.split(' ')
const storageKey = 'sau.publish.v1'
const storageError = ref(false),
  busy = ref(false),
  showUpload = ref(false),
  dialog = ref(false)
const queue = ref([]),
  progress = ref(0),
  stop = ref(false)
const total = computed(() => queue.value.reduce((sum, item) => sum + item.amount, 0))
const emptyTask = (id) => ({
  id,
  type: platforms[0].id,
  accounts: [],
  videos: [],
  title: '',
  topics: '',
  mode: 'immediate',
  startDays: 0,
  hours: [10],
  cover: null,
  productTitle: '',
  productLink: '',
  state: '',
  detail: ''
})

// 仅暂存编辑字段与库内 ID；请求参数和账号文件名始终由当前工作区数据生成。
function restore() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey))
    if (saved?.tasks?.length) {
      for (const item of saved.tasks) {
        if (item.state === 'running') {
          item.state = 'unknown'
          item.detail = '上次提交期间页面已关闭，未能获取结果。'
        }
      }
      return saved
    }
  } catch {
    storageError.value = true
  }
  return { tasks: [emptyTask(1)], active: 1 }
}
const saved = restore(),
  tasks = ref(saved.tasks),
  activeId = ref(saved.active)
const current = computed(() => tasks.value.find((t) => t.id === activeId.value) || tasks.value[0])
const pending = computed(() => tasks.value.filter((t) => !t.state))
watch(
  [tasks, activeId],
  () => {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify({ tasks: tasks.value, active: current.value.id }))
    } catch {
      storageError.value = true
    }
  },
  { deep: true }
)

const available = (a) => a?.status === 1 && !!a.filePath
const platformName = (type) => platforms.find((p) => p.id === type)?.name
const platformAccounts = computed(() => studio.accounts.filter((a) => a.type === current.value.type))
const accountMap = computed(() => new Map(studio.accounts.map((a) => [a.id, a])))
const accountNames = (t) =>
  t.accounts.map((id) => `${accountMap.value.get(id)?.name || '不可用'} #${id}`).join('、')
const videos = computed(() =>
  studio.files.filter((f) => f.kind === 'video' && /\.(mp4|mov|avi|mkv|m4v|webm|flv|wmv)$/i.test(f.file_path))
)
const images = computed(() =>
  studio.files.filter((f) => f.kind === 'image' && /\.(jpe?g|png|webp|bmp)$/i.test(f.file_path))
)
const videoMap = computed(() => new Map(videos.value.map((f) => [f.id, f])))
const imageMap = computed(() => new Map(images.value.map((f) => [f.id, f])))
const fileLabel = (f) => `${f.filename} · #${f.id}`
const count = (t) => t.accounts.length * t.videos.length
const titleLimit = (t) => ({ 1: 20, 3: 30 })[t.type] || 100
const tags = (t) => [...new Set(t.topics.split(/[\s#＃,，、]+/).filter(Boolean))]
function removeTag(tag) {
  current.value.topics = tags(current.value)
    .filter((item) => item !== tag)
    .join(' ')
}

function addTask(source) {
  const id = Math.max(...tasks.value.map((t) => t.id)) + 1
  const task = source ? { ...JSON.parse(JSON.stringify(source)), id, state: '', detail: '' } : emptyTask(id)
  tasks.value.push(task)
  activeId.value = id
  nextTick(() =>
    document
      .querySelector('.publish-center .tab.active')
      ?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  )
}
async function removeTask(item) {
  if (busy.value) return
  const ok = await ElMessageBox.confirm(
    `确定移除任务 ${item.id} 的编辑内容？不会删除素材或撤回已提交的内容。`,
    '移除任务',
    { confirmButtonText: '移除', cancelButtonText: '取消' }
  ).catch(() => false)
  if (!ok) return
  const index = tasks.value.indexOf(item)
  tasks.value.splice(index, 1)
  if (!tasks.value.length) tasks.value.push(emptyTask(1))
  if (activeId.value === item.id) activeId.value = (tasks.value[index] || tasks.value.at(-1)).id
}
async function reopen() {
  const item = current.value
  const ok = await ElMessageBox.confirm(
    '请先核实平台记录。重新编辑会让该任务再次参与批量提交，可能导致重复发布。',
    '重新编辑任务',
    { confirmButtonText: '已核实，重新编辑', cancelButtonText: '保留记录' }
  ).catch(() => false)
  if (ok) {
    item.state = ''
    item.detail = ''
  }
}
function selectPlatform(type) {
  const t = current.value
  if (type === t.type) return
  t.type = type
  t.accounts = []
  if (t.mode === 'draft') t.mode = 'immediate'
}
function move(index, delta) {
  const ids = current.value.videos
  ids.splice(index + delta, 0, ids.splice(index, 1)[0])
}
let uploadKind
function upload(kind) {
  uploadKind = kind
  showUpload.value = true
}
function onUploaded(files) {
  const t = current.value
  if (uploadKind === 'video') {
    const ids = files.filter((f) => videoMap.value.has(f.id)).map((f) => f.id)
    t.videos = [...new Set([...t.videos, ...ids])]
    if (ids.length !== files.length) ElMessage.warning('仅将可发布的视频加入当前任务，其他文件留在素材库。')
  } else if (files.length === 1 && imageMap.value.has(files[0].id)) t.cover = files[0].id
  else ElMessage.info('请从素材库选择一张 JPG、PNG、WebP 或 BMP 图片作为封面。')
}

// 直达发布页时先等 App 的首轮刷新。已有选择冲突时保留原任务，另建一个。
function preselect() {
  const { material, account, ...query } = route.query
  if (
    route.name !== 'PublishCenter' ||
    (material === undefined && account === undefined) ||
    studio.loading ||
    busy.value ||
    dialog.value ||
    showUpload.value
  )
    return
  if ((material !== undefined && studio.fileError) || (account !== undefined && studio.accountError)) return
  const lookup = (map, id) => typeof id === 'string' && /^\d+$/.test(id) && map.get(Number(id))
  const video = lookup(videoMap.value, material),
    person = lookup(accountMap.value, account)
  const valid = available(person) && platformName(person.type)
  if (material !== undefined && !video) ElMessage.warning('该素材不存在或格式不支持视频发布。')
  if (account !== undefined && !valid) ElMessage.warning('该账号不可用，请检查登录状态。')
  if (video || valid) {
    const t = current.value
    if (
      t.state ||
      (video && t.videos.length && !t.videos.includes(video.id)) ||
      (valid && t.accounts.length && !t.accounts.includes(person.id)) ||
      (valid &&
        t.type !== person.type &&
        (t.title || t.topics || t.cover || t.productTitle || t.productLink || t.mode !== 'immediate'))
    ) {
      addTask()
      ElMessage.info('原任务已保留，已为本次选择新建任务。')
    }
    if (valid) {
      selectPlatform(person.type)
      if (!current.value.accounts.includes(person.id)) current.value.accounts.push(person.id)
    }
    if (video && !current.value.videos.includes(video.id)) current.value.videos.push(video.id)
  }
  router.replace({ path: route.path, query, hash: route.hash })
}
function beforeUnload(event) {
  if (busy.value) {
    event.preventDefault()
    event.returnValue = ''
  }
}
onMounted(() => {
  nextTick(preselect)
  window.addEventListener('beforeunload', beforeUnload)
})
onBeforeUnmount(() => window.removeEventListener('beforeunload', beforeUnload))
onBeforeRouteLeave(() => !busy.value)
watch([() => route.fullPath, () => studio.loading, dialog, showUpload], preselect)

const hourLabel = (h) => `${String(h).padStart(2, '0')}:00`
const timeLabel = (t) =>
  t.mode === 'draft'
    ? '仅保存草稿'
    : t.mode === 'immediate'
      ? '立即发布'
      : `${t.startDays ? '后天' : '明天'}起 · ${t.hours.map(hourLabel).join('、') || '待选时段'}`
function slot(t, index) {
  const date = new Date()
  date.setDate(date.getDate() + 1 + t.startDays + Math.floor(index / t.hours.length))
  date.setHours(t.hours[index % t.hours.length], 0, 0, 0)
  return date
}
function slotLabel(t, index) {
  if (!t.hours.length) return '待选时段'
  const date = slot(t, index)
  return `${date.getFullYear()}/${date.getMonth() + 1}/${date.getDate()} ${hourLabel(date.getHours())}`
}
function validate(t) {
  if (studio.loading || studio.checking) return '正在同步账号和素材'
  if (studio.accountError || studio.fileError) return '请先刷新账号和素材'
  if (!platformName(t.type)) return '请选择发布平台'
  if (!t.accounts.length) return '请选择发布账号'
  if (
    t.accounts.some((id) => !available(accountMap.value.get(id)) || accountMap.value.get(id).type !== t.type)
  )
    return '账号已失效或不匹配，请重新选择'
  if (!t.videos.length) return '请选择视频素材'
  if (t.videos.some((id) => !videoMap.value.has(id))) return '有视频不可用，请重新选择'
  if (!t.title.trim()) return '请填写标题'
  if ([...t.title.trim()].length > titleLimit(t)) return `标题不能超过 ${titleLimit(t)} 个字`
  if (t.type === 4 && tags(t).length > 3) return '快手最多添加 3 个话题'
  if (t.type === 1 && tags(t).length > 10) return '小红书最多添加 10 个话题'
  if (t.type === 3) {
    if (t.cover && !imageMap.value.has(t.cover)) return '封面不可用，请重新选择'
    if (!!t.productTitle.trim() !== !!t.productLink.trim()) return '商品短标题与链接需一同填写'
    if (t.productLink.trim() && !/^https?:\/\/[^\s/]+/i.test(t.productLink.trim()))
      return '请输入有效的商品链接'
  }
  if (t.mode === 'scheduled') {
    if (!t.hours.length) return '请选择每日时段'
    if (slot(t, 0).getTime() <= Date.now() + 7200000) return '首条发布时间需晚于当前时间 2 小时'
  }
  if (t.mode === 'draft' && t.type !== 2) return '仅视频号支持保存草稿'
  return ''
}
const problem = computed(() => validate(current.value))

// 核对弹窗与提交使用同一份快照，避免确认后账号、素材或日期悄然改变。
function snapshot(t) {
  const timed = t.mode === 'scheduled'
  const cover = t.type === 3 && imageMap.value.get(t.cover)
  const data = {
    type: t.type,
    title: t.title.trim(),
    tags: tags(t),
    accountList: t.accounts.map((id) => accountMap.value.get(id).filePath),
    fileList: t.videos.map((id) => videoMap.value.get(id).file_path),
    enableTimer: timed,
    ...(timed ? { videosPerDay: t.hours.length, dailyTimes: [...t.hours], startDays: t.startDays } : {}),
    isDraft: t.type === 2 && t.mode === 'draft'
  }
  if (t.type === 3)
    Object.assign(data, {
      productLink: t.productLink.trim(),
      productTitle: t.productTitle.trim(),
      thumbnail: cover?.file_path || ''
    })
  return {
    id: t.id,
    platform: platformName(t.type),
    accounts: accountNames(t),
    timing: timeLabel(t),
    amount: count(t),
    cover: cover && fileLabel(cover),
    data,
    files: t.videos.map((id, i) => fileLabel(videoMap.value.get(id)) + (timed ? ` · ${slotLabel(t, i)}` : ''))
  }
}
function review(list) {
  if (busy.value || dialog.value || !list.length) return
  for (const t of list) {
    const error = validate(t)
    if (error || t.state) {
      activeId.value = t.id
      return ElMessage.warning(`任务 ${t.id}：${error || '请先核实提交记录'}`)
    }
  }
  queue.value = list.map(snapshot)
  dialog.value = true
}
async function submit() {
  if (busy.value || !dialog.value || !queue.value.length) return
  busy.value = true
  stop.value = false
  progress.value = 0
  try {
    for (const item of queue.value) {
      if (stop.value) return ElMessage.info('已停止，后续任务未提交。')
      const t = tasks.value.find((task) => task.id === item.id)
      if (!t || t.state || validate(t) || JSON.stringify(snapshot(t)) !== JSON.stringify(item)) {
        ElMessage.warning(`已停止，任务 ${item.id} 未提交。数据或时间有变，请重新核对。`)
        return
      }
      progress.value++
      activeId.value = t.id
      t.state = 'running'
      t.detail = '等待本地服务响应'
      try {
        const response = await http.post('/postVideo', item.data)
        if (response?.code !== 200) throw new Error(response?.msg || '未收到有效的提交回执')
        t.state = 'sent'
        t.detail = '服务已返回提交回执，最终结果以平台为准。'
      } catch (error) {
        t.state = 'unknown'
        t.detail = `${error.message || '提交结果未知'}。部分内容可能已提交，请勿直接重试。`
        ElMessage.warning(`任务 ${item.id} 未能确认完成，已停止。后续任务未提交。`)
        return
      }
    }
    ElMessage.success(`${queue.value.length} 个任务已收到提交回执，请到平台核实。`)
  } finally {
    busy.value = false
    dialog.value = false
  }
}
</script>

<style scoped lang="scss">
.publish-center {
  container-type: inline-size;
}
.tabs,
.tab,
.tab button,
.platforms button,
.video-row,
.cover,
.check,
.tags button {
  display: flex;
  align-items: center;
}
.tabs {
  gap: 8px;
  overflow-x: auto;
  padding: 4px;
  margin: -4px -4px 12px;
}
.tab {
  flex: none;
  background: white;
  border: 1px solid var(--line);
  border-radius: 10px;
  color: var(--muted);
  &.active {
    border-color: var(--accent);
    color: var(--accent);
    background: var(--subtle);
  }
  button {
    gap: 8px;
    padding: 8px 4px 8px 12px;
    white-space: nowrap;
    font-weight: 500;
  }
  button.close {
    padding: 12px 8px;
    color: var(--muted);
  }
  button.close:hover {
    color: var(--danger);
  }
  .ellipsis {
    max-width: 168px;
  }
  .platform-mark {
    width: 20px;
    height: 20px;
    border-radius: 6px;
  }
}
.between,
.receipt {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}
.receipt {
  padding: 16px 20px;
  margin-bottom: 16px;
  overflow-wrap: anywhere;
}
.sent {
  color: var(--accent);
}
.unknown {
  color: var(--danger);
}
.layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(276px, 29%);
  align-items: start;
  gap: 20px;
}
.editor {
  padding: 0 24px;
  &[inert] {
    background: var(--canvas);
  }
  section {
    padding: 24px 0;
  }
  section + section {
    border-top: 1px solid var(--line);
  }
  section > .between,
  section > h2 {
    margin-bottom: 12px;
  }
  .field {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 6px;
    margin-top: 12px;
  }
}
.platforms {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  margin-bottom: 12px;
  button {
    justify-content: center;
    gap: 8px;
    padding: 8px 4px;
    border: 1px solid var(--line);
    border-radius: 8px;
  }
  button:hover {
    border-color: var(--accent);
  }
  button[aria-pressed='true'] {
    color: var(--accent);
    border-color: var(--accent);
    background: var(--subtle);
    font-weight: 500;
  }
  .platform-mark {
    width: 24px;
    height: 24px;
    border-radius: 6px;
  }
}
.note,
.check {
  font-size: 13px;
  line-height: 1.6;
  color: var(--muted);
  margin-top: 8px;
}
.video-row {
  gap: 4px;
  margin-top: 8px;
  padding: 8px;
  background: var(--soft);
  border-radius: 8px;
  .index {
    font: 13px var(--mono);
    color: var(--muted);
    text-align: center;
    min-width: 28px;
  }
  .file {
    flex: 1;
    min-width: 0;
  }
  a {
    display: block;
  }
  a:hover {
    color: var(--accent);
    text-decoration: underline;
  }
  .icon-btn {
    min-width: 32px;
    height: 32px;
  }
  .icon-btn:hover:not(:disabled) {
    background: white;
  }
}
.tags {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 8px;
  button:not(.action-link) {
    padding: 4px 8px;
    border-radius: 6px;
    background: var(--soft);
    gap: 4px;
    font-size: 13px;
    overflow-wrap: anywhere;
  }
  button:hover {
    color: var(--accent);
  }
}
.options {
  margin-top: 16px;
  summary {
    cursor: pointer;
    color: var(--accent);
  }
  .between {
    margin: 16px 0 8px;
  }
}
.cover {
  gap: 12px;
  img {
    width: 84px;
    height: 48px;
    object-fit: contain;
    background: var(--soft);
    border-radius: 6px;
  }
}
.timing {
  display: grid;
  grid-template-columns: 124px minmax(0, 1fr);
  gap: 12px;
}
.summary {
  position: sticky;
  top: 84px;
  padding: 20px;
  overflow-wrap: anywhere;
  .count {
    padding: 16px;
    margin: 16px 0;
    border-radius: 10px;
    background: var(--soft);
  }
  strong {
    font: 500 32px/1.2 var(--mono);
    color: var(--accent);
  }
  .count p {
    color: var(--muted);
    font-size: 13px;
    margin-top: 4px;
  }
  dl {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 12px 16px;
    font-size: 13px;
  }
  dt {
    color: var(--muted);
  }
  dd {
    margin: 0;
    text-align: right;
  }
  .check {
    border-top: 1px solid var(--line);
    margin-top: 16px;
    padding-top: 16px;
    gap: 8px;
  }
  .check .el-icon {
    color: var(--accent);
    font-size: 16px;
  }
  .btn {
    width: 100%;
    margin-top: 12px;
  }
}
.reviews {
  overflow-y: auto;
  max-height: 52vh;
  overflow-wrap: anywhere;
  margin-top: 12px;
  article {
    padding: 16px 4px;
    border-top: 1px solid var(--line);
  }
  .between {
    color: var(--accent);
    margin-bottom: 8px;
  }
  ol {
    padding-left: 24px;
    margin: 8px 0 0;
  }
}
.actions {
  justify-content: flex-end;
}
@container (max-width: 820px) {
  .layout {
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
  }
  .summary {
    position: static;
  }
}
@container (max-width: 500px) {
  .editor {
    padding: 0 16px;
    section {
      padding: 20px 0;
    }
  }
  .platforms {
    grid-template-columns: repeat(2, 1fr);
  }
  .timing {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
  }
  .video-row {
    gap: 0;
    padding: 8px 4px;
  }
  .tab .ellipsis {
    max-width: 124px;
  }
}
</style>
