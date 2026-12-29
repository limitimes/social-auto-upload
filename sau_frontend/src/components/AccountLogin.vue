<template>
  <el-dialog
    v-model="visible"
    :title="initial.id ? '重新扫码' : '添加账号'"
    width="min(520px, calc(100% - 24px))"
    align-center
    append-to-body
    :close-on-click-modal="false"
    @close="disconnect"
    @closed="emit('closed')"
  >
    <div v-if="phase === 'success'" class="result" role="status">
      <el-icon><CircleCheckFilled /></el-icon>
      <h3>已添加{{ platform.name }}账号</h3>
      <p>{{ name.trim() }}</p>
      <p v-if="initial.id" class="muted">原记录 #{{ initial.id }} 仍保留在账号列表中</p>
    </div>
    <template v-else>
      <ol class="steps">
        <li :aria-current="editing ? 'step' : undefined"><span>1</span>账号信息</li>
        <li :aria-current="!editing ? 'step' : undefined"><span>2</span>扫码登录</li>
      </ol>
      <form v-if="editing" id="account-login-form" @submit.prevent="connect">
        <fieldset>
          <legend>发布平台</legend>
          <div class="platforms">
            <button
              v-for="item in choices"
              :key="item.id"
              type="button"
              :aria-pressed="type === item.id"
              @click="type = item.id"
            >
              <PlatformMark :type="item.id" />{{ item.name }}
              <el-icon v-if="type === item.id"><Check /></el-icon>
            </button>
          </div>
        </fieldset>
        <label for="account-name">账号名称</label>
        <el-input id="account-name" v-model="name" placeholder="例如：工作室主号" clearable />
        <p class="hint muted">名称仅用于在这里区分账号，不会修改平台昵称。</p>
        <p v-if="type === 3" class="notice">获取二维码时会打开抖音创作者中心。扫码后请在手机上确认；如需安全验证，请直接在新窗口完成，不要关闭该窗口。</p>
        <p v-if="type === 1" class="notice">获取二维码时会打开小红书创作者中心。也可以直接在弹出的 Chrome 窗口登录，请保留该窗口直到账号添加完成。</p>
        <p v-if="initial.id" class="notice">
          扫码成功后会新增一条账号记录，不会覆盖原记录 #{{ initial.id }}。建议使用不同的名称。
        </p>
      </form>
      <div v-else class="scan">
        <div class="identity">
          <PlatformMark :type="type" />{{ platform.name }}<span>{{ name.trim() }}</span>
        </div>
        <div v-if="phase === 'error'" class="result error" role="alert">
          <el-icon><WarningFilled /></el-icon>
          <h3>登录未完成</h3>
          <p>{{ error }}</p>
          <a v-if="type === 1" class="action-link" href="https://creator.xiaohongshu.com/login"
            target="_blank" rel="noopener noreferrer">打开小红书创作者中心<el-icon><TopRight /></el-icon></a>
        </div>
        <div v-else-if="phase === 'progress'" class="result" role="status">
          <el-icon class="is-loading"><Loading /></el-icon>
          <h3>{{ progressText }}</h3>
          <p v-if="type === 1">请在工作台弹出的 Chrome 窗口扫码或使用官方提供的登录方式。不要关闭该窗口，完成后这里会自动更新。</p>
          <p v-else>请保留抖音创作者中心窗口，完成后这里会自动更新。</p>
        </div>
        <template v-else>
          <div class="qr" :aria-busy="phase === 'loading'">
            <img
              v-if="qrCodeData"
              v-show="phase === 'scanning'"
              :src="qrCodeData"
              alt="登录二维码"
              @load="imageLoaded"
              @error="imageFailed"
            />
            <el-icon v-if="phase === 'loading'" class="is-loading"><Loading /></el-icon>
          </div>
          <h3 role="status">{{ phase === 'loading' ? '正在获取二维码' : `请使用${scanner}扫一扫` }}</h3>
          <p class="muted">
            {{
              phase === 'loading'
                ? `请保持窗口打开，已等待 ${elapsed} 秒`
                : '扫码后在手机上确认登录，完成前请勿关闭窗口。'
            }}
          </p>
        </template>
      </div>
    </template>
    <template #footer>
      <div class="actions">
        <button v-if="phase === 'success'" class="btn primary" @click="visible = false">完成</button>
        <template v-else-if="editing">
          <button class="btn" @click="visible = false">取消</button>
          <button
            class="btn primary"
            type="submit"
            form="account-login-form"
            :disabled="!platform || !name.trim()"
          >
            获取二维码
          </button>
        </template>
        <template v-else>
          <button class="btn" @click="visible = false">{{ phase === 'error' ? '关闭' : '取消登录' }}</button>
          <template v-if="phase === 'error'">
            <button class="btn" @click="phase = 'edit'">修改信息</button>
            <button class="btn primary" @click="connect">重试</button>
          </template>
          <button v-else-if="phase === 'scanning'" class="btn" @click="connect">刷新二维码</button>
        </template>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { platforms } from '@/stores/studio'
import { API_BASE } from '@/utils/request'
import PlatformMark from '@/components/PlatformMark.vue'

const props = defineProps({ initial: { type: Object, required: true } })
const emit = defineEmits(['added', 'closed'])
const visible = ref(true)
const type = ref(props.initial.type)
const name = ref(props.initial.name || '')
const choices = props.initial.id ? platforms.filter((p) => p.id === type.value) : platforms
const platform = computed(() => choices.find((p) => p.id === type.value))
const scanner = computed(() => (type.value === 2 ? '微信' : `${platform.value.name} App `))
const phase = ref('edit')
const editing = computed(() => phase.value === 'edit')
const qrCodeData = ref('')
const error = ref('')
const progressText = ref('')
const stages = {
  scanned: '已扫码，请在抖音 App 上确认登录',
  verify: '请在抖音官方窗口完成人工验证',
  checking: '正在确认创作者中心登录状态',
  saving: '已确认登录，正在保存账号'
}
const failures = {
  timeout: '等待抖音确认超时。请重新获取二维码，并在手机和浏览器中完成确认。',
  expired: '抖音二维码已过期，请重新获取。',
  closed: '抖音登录窗口已关闭，账号未添加。',
  invalid_session: '抖音尚未返回完整的登录状态，账号未保存。',
  save_failed: '登录已确认，但本地保存失败。请检查磁盘和数据库状态。'
}
const elapsed = ref(0)
let eventSource = null
let qrTimer = null
let clock = null

function clearQRCodeTimer() {
  clearTimeout(qrTimer)
  clearInterval(clock)
}

function disconnect() {
  clearQRCodeTimer()
  eventSource?.close()
  eventSource = null
  qrCodeData.value = ''
}

function fail(message) {
  disconnect()
  error.value = message
  phase.value = 'error'
}

function imageLoaded(event) {
  if (!eventSource || event.target.src !== qrCodeData.value) return
  clearQRCodeTimer()
  phase.value = 'scanning'
  // 平台等待扫码最多 200 秒，另留时间给服务端保存和检查会话。
  qrTimer = setTimeout(() => fail('等待登录结果超时。若已确认登录，请先刷新账号列表再重试。'), 240000)
}

function imageFailed(event) {
  if (eventSource && event.target.src === qrCodeData.value) fail('二维码图片加载失败，请重试。')
}

function connect() {
  if (!platform.value || !name.value.trim() || phase.value === 'loading') return
  disconnect()
  phase.value = 'loading'
  elapsed.value = 0
  const query = new URLSearchParams({ type: type.value, id: name.value.trim() })
  if (type.value === 1 || type.value === 3) query.set('headed', '1')
  error.value = ''
  progressText.value = ''
  try {
    eventSource = new EventSource(`${API_BASE}/login?${query}`)
  } catch {
    fail('无法连接登录服务，请检查服务地址和浏览器设置。')
    return
  }
  const source = eventSource
  clock = setInterval(() => elapsed.value++, 1000)
  qrTimer = setTimeout(() => fail('获取二维码超时，请检查网络后重试。'), 45000)
  source.onerror = () => {
    if (source === eventSource) fail('登录服务连接中断，请检查网络或服务状态后重试。')
  }
  source.addEventListener('login_progress', (event) => {
    if (source !== eventSource) return
    const stage = event.data.trim()
    if (type.value === 1) {
      const reasons = {
        xhs_network: '小红书提示：当前网络存在风险，请切换可靠网络后重试。本次登录已停止。',
        xhs_unavailable: '小红书创作者中心返回异常页面，本次登录已停止。',
        xhs_page_error: '工作台启动的 Chrome 未能加载小红书创作者登录页。',
        xhs_closed: '小红书登录窗口已关闭，账号未添加。',
        xhs_qr_missing: '已打开小红书登录页，但未识别到可用的二维码。',
        xhs_timeout: '等待小红书登录超时，账号未添加。',
        xhs_unverified: '未能确认小红书创作者中心登录状态，账号未保存。'
      }
      if (Object.hasOwn(reasons, stage)) error.value = reasons[stage]
      if (stage !== 'xhs_manual') return
      progressText.value = '二维码未同步，请在小红书窗口登录'
    } else if (type.value === 3) {
      if (Object.hasOwn(failures, stage)) {
        error.value = failures[stage]
        return
      }
      if (!Object.hasOwn(stages, stage)) return
      progressText.value = stages[stage]
    } else return
    clearQRCodeTimer()
    qrCodeData.value = ''
    phase.value = 'progress'
    qrTimer = setTimeout(() => fail('等待登录结果超时，请先刷新账号列表核实。'), 240000)
  })
  source.onmessage = (event) => {
    // 忽略已取消或已刷新的连接，收到终态立即关闭以阻止自动重连。
    if (source !== eventSource) return
    const data = event.data.trim()
    if (data === '200') {
      disconnect()
      phase.value = 'success'
      emit('added', type.value)
    } else if (data === '500') {
      fail(error.value || '登录未完成。请检查官方登录窗口和网络连接，确认账号列表后再重试。')
    } else if (data === 'qr_error') {
      fail(error.value || `未能加载${platform.value.name}二维码，请检查官方登录页是否可访问后重试。`)
    } else if (/^data:image\/[\w.+-]+;base64,/i.test(data)) {
      qrCodeData.value = data
    } else if (/^(iVBORw0KGgo|\/9j\/|R0lGOD|UklGR)/.test(data)) {
      const format = data.startsWith('/9j/')
        ? 'jpeg'
        : data.startsWith('R0lGOD')
          ? 'gif'
          : data.startsWith('UklGR')
            ? 'webp'
            : 'png'
      qrCodeData.value = `data:image/${format};base64,${data}`
    } else {
      fail('二维码数据格式错误，请重试。')
    }
  }
}

onBeforeUnmount(disconnect)
</script>

<style lang="scss" scoped>
.steps,
.steps li,
.identity,
.actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.steps {
  padding: 0 0 20px;
  margin: 0 0 20px;
  border-bottom: 1px solid var(--line);
  color: var(--muted);
  li:first-child {
    flex: 1;
  }
  li:first-child::after {
    content: '';
    flex: 1;
    height: 1px;
    background: var(--line);
  }
  span {
    display: grid;
    place-items: center;
    border-radius: 50%;
    width: 24px;
    height: 24px;
    background: var(--soft);
    font: 13px var(--mono);
  }
  [aria-current] {
    color: var(--accent);
    font-weight: 600;
  }
  [aria-current] span {
    background: var(--accent);
    color: white;
  }
}
fieldset {
  padding: 0;
  border: 0;
  margin: 0 0 20px;
  min-width: 0;
}
legend,
label {
  display: block;
  padding: 0;
  margin-bottom: 8px;
  color: var(--ink);
  font-weight: 500;
}
.platforms {
  display: grid;
  gap: 8px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  button {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 12px;
    background: white;
    border-radius: 10px;
    color: var(--ink);
    border: 1px solid var(--line);
    font: inherit;
    cursor: pointer;
  }
  button:hover,
  [aria-pressed='true'] {
    border-color: var(--accent);
    color: var(--accent);
  }
  [aria-pressed='true'] {
    background: var(--soft);
  }
  .el-icon {
    margin-left: auto;
  }
}
p {
  margin: 8px 0 0;
  line-height: 1.6;
  font-size: 13px;
  overflow-wrap: anywhere;
}
.notice {
  padding: 12px;
  background: #fff6e7;
  color: #8c4c08;
  border-radius: 8px;
}
.identity {
  justify-content: center;
  color: var(--ink);
  white-space: nowrap;
  span {
    overflow: hidden;
    text-overflow: ellipsis;
  }
}
.scan,
.result {
  text-align: center;
}
.qr {
  display: grid;
  place-items: center;
  width: min(236px, 100%);
  aspect-ratio: 1;
  margin: 20px auto;
  padding: 12px;
  background: white;
  border: 1px solid var(--line);
  border-radius: 12px;
  color: var(--accent);
  font-size: 32px;
}
.qr img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  min-width: 0;
}
h3 {
  font-size: 16px;
  margin: 12px 0 0;
  color: var(--ink);
  font-weight: 600;
}
.result {
  padding: 36px 12px;
  .el-icon {
    font-size: 40px;
    color: var(--accent);
  }
}
.error .el-icon {
  color: #a65511;
}
.actions {
  flex-wrap: wrap;
  justify-content: flex-end;
}
@media (max-width: 420px) {
  .platforms button {
    padding: 8px;
    gap: 4px;
  }
  .platforms .el-icon {
    display: none;
  }
}
</style>
