<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { API_BASE } from '@/utils/request'

const route = useRoute()
const router = useRouter()
const base = new URL(API_BASE || '/', location.origin).href.replace(/\/$/, '')
const specUrl = `${base}/openapi.json`
const guideUrl = `${base}/llms.txt`
const spec = ref(null)
const guide = ref('')
const failed = ref(false)
const search = ref('')
const manualText = ref('')

async function loadDocs() {
  failed.value = false
  try {
    // 不走业务响应拦截器；页面只请求两份文档，不会调用示例接口。
    const [schema, text] = await Promise.all([fetch(specUrl), fetch(guideUrl)])
    if (!schema.ok || !text.ok) throw new Error('Documentation unavailable')
    const data = await schema.json()
    if (!data.paths || !data.tags || !text.headers.get('content-type')?.startsWith('text/plain')) {
      throw new Error('Invalid documentation')
    }
    guide.value = await text.text()
    spec.value = data
  } catch {
    failed.value = true
  }
}
onMounted(loadDocs)

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch {
    manualText.value = text
  }
}

const operations = computed(() =>
  Object.entries(spec.value?.paths || {}).flatMap(([path, methods]) =>
    Object.entries(methods).map(([method, op]) => ({ ...op, path, method: method.toUpperCase() }))
  )
)
const matches = computed(() => {
  const keyword = search.value.trim().toLowerCase()
  if (!keyword) return operations.value
  return operations.value.filter((op) => {
    const terms = [
      op.method,
      op.path,
      op.summary,
      op.description,
      ...op.tags,
      ...fields(op).map((field) => `${field.name} ${field.description}`),
      op.responses[200].description
    ]
    return terms.join(' ').toLowerCase().includes(keyword)
  })
})
const groups = computed(() =>
  spec.value.tags
    .map(({ name }) => ({
      name,
      items: matches.value.filter((op) => op.tags.includes(name))
    }))
    .filter((group) => group.items.length)
)
const current = computed(
  () => matches.value.find((op) => op.operationId === route.query.op) || matches.value[0]
)
const target = (op) => ({ path: route.path, query: { op: op.operationId } })
watch(
  () => route.query.op,
  () => {
    const detail = document.querySelector('.docs .detail')
    if (detail && detail.getBoundingClientRect().top < 72) detail.scrollIntoView({ block: 'start' })
  },
  { flush: 'post' }
)
const deepLink = computed(() => new URL(router.resolve(target(current.value)).href, location.href).href)
const agentText = computed(() => `${guide.value}\n当前基址：${base}\nOpenAPI：${specUrl}\n`)

function fields(op) {
  if (op.parameters) return op.parameters
  if (!op.requestBody) return []
  const { schema } = Object.values(op.requestBody.content)[0]
  const row = schema.type === 'array' ? schema.items : schema
  return Object.entries(row.properties).map(([name, field]) => ({
    name,
    schema: field,
    description: field.description,
    required: row.required.includes(name)
  }))
}
function typeLabel(schema) {
  if (schema.format === 'binary') return 'file'
  if (schema.type === 'array') return `${schema.items.type}[]`
  return Array.isArray(schema.type) ? schema.type.join(' | ') : schema.type
}
const params = computed(() => fields(current.value))
const requestType = computed(() => Object.keys(current.value.requestBody?.content || {})[0])
const request = computed(() => current.value.requestBody?.content[requestType.value])
const success = computed(() => current.value.responses[200])
const responseType = computed(() => Object.keys(success.value.content)[0])
const sample = computed(() => success.value.content[responseType.value].example)
const errors = computed(() => Object.entries(current.value.responses).filter(([status]) => status !== '200'))
const json = (value) => JSON.stringify(value, null, 2)
const quote = (value) => `'${String(value).replaceAll("'", "'\\''")}'`
const curl = computed(() => {
  const op = current.value
  // 有副作用或涉及凭据时不带实际主机地址，防止复制后误执行。
  const url = new URL(base + op.path)
  for (const param of op.parameters || []) url.searchParams.set(param.name, param.example)
  const endpoint = op['x-requires-confirmation'] ? `<本机基址>${op.path}${url.search}` : url.href
  const args = [`curl${responseType.value === 'text/event-stream' ? ' -N' : ''} ${quote(endpoint)}`]
  if (requestType.value === 'application/json') {
    args.push(
      "-H 'Content-Type: application/json'",
      `--data-raw ${quote(JSON.stringify(request.value.example))}`
    )
  } else if (requestType.value === 'multipart/form-data') {
    for (const [name, value] of Object.entries(request.value.example))
      args.push(`-F ${quote(`${name}=${value}`)}`)
  }
  if (op.path === '/getFile') args.push("--output 'demo-preview.mp4'")
  if (op.path === '/downloadCookie') args.push('--output "${PRIVATE_OUTPUT:?请指定仅本人可读的保存位置}"')
  return args.join(' \\\n  ')
})
</script>

<template>
  <div class="docs">
    <div class="page-head">
      <div>
        <h1>API 文档</h1>
        <p>本地 Web 接口参考 · 使用脱敏示例，不会执行示例操作</p>
      </div>
      <div class="toolbar">
        <a class="btn" :href="specUrl" download="openapi.json"
          ><el-icon><Download /></el-icon>下载 OpenAPI</a
        >
        <button class="btn primary" :disabled="!guide" @click="copy(agentText)">
          <el-icon><CopyDocument /></el-icon>复制给 Agent
        </button>
      </div>
    </div>
    <div v-if="failed" class="panel notice" role="alert">
      文档加载失败，请确认本地后端已启动且代理配置正确。
      <button class="btn" @click="loadDocs">重新加载</button>
    </div>
    <el-skeleton v-else-if="!spec" :rows="8" animated />
    <template v-else>
      <details class="panel intro">
        <summary>
          接入与安全说明 <code>{{ base }}</code>
        </summary>
        <p>{{ spec.info.description }}</p>
        <div class="toolbar">
          <button class="action-link" @click="copy(base)">复制基址</button>
          <button class="action-link" @click="copy(specUrl)">复制 OpenAPI 链接</button>
          <button class="action-link" @click="copy(guideUrl)">复制 llms.txt 链接</button>
          <a class="action-link" :href="guideUrl" target="_blank" rel="noopener noreferrer"
            >查看 Agent 指南 <el-icon><TopRight /></el-icon
          ></a>
        </div>
      </details>
      <div class="reference">
        <nav class="panel catalog" aria-label="接口目录">
          <el-input
            v-model="search"
            clearable
            placeholder="搜索接口、路径或参数"
            aria-label="搜索接口、路径或参数"
          >
            <template #prefix
              ><el-icon><Search /></el-icon
            ></template>
          </el-input>
          <div class="links">
            <div v-for="group in groups" :key="group.name">
              <h3>
                {{ group.name }} <small>{{ group.items.length }}</small>
              </h3>
              <router-link
                v-for="op in group.items"
                :key="op.operationId"
                :to="target(op)"
                :class="{ selected: current === op }"
              >
                <span class="verb" :class="op.method">{{ op.method }}</span
                >{{ op.summary }}
              </router-link>
            </div>
          </div>
          <select
            v-if="current"
            class="mobile-pick"
            aria-label="选择接口"
            :value="current.operationId"
            @change="router.push({ path: route.path, query: { op: $event.target.value } })"
          >
            <optgroup v-for="group in groups" :key="group.name" :label="group.name">
              <option v-for="op in group.items" :key="op.operationId" :value="op.operationId">
                {{ op.method }} · {{ op.summary }}
              </option>
            </optgroup>
          </select>
        </nav>
        <div v-if="!current" class="panel notice">
          没有匹配的接口。<button class="action-link" @click="search = ''">清空搜索</button>
        </div>
        <article v-else :key="current.operationId" class="panel detail">
          <div class="toolbar split">
            <h2>{{ current.summary }}</h2>
            <button class="action-link" @click="copy(deepLink)">
              <el-icon><Link /></el-icon>复制文档链接
            </button>
          </div>
          <div class="toolbar path">
            <span class="verb" :class="current.method">{{ current.method }}</span
            ><code>{{ current.path }}</code>
            <small :class="{ caution: current['x-requires-confirmation'] }">
              {{ current['x-side-effect'] }}{{ current['x-sensitive'] ? ' · 敏感' : ''
              }}{{ current['x-requires-confirmation'] ? ' · 需确认' : '' }}
            </small>
          </div>
          <p>{{ current.description }}</p>
          <section>
            <div class="toolbar split">
              <h3>请求参数{{ request?.schema.type === 'array' ? ' · 数组中的每一项' : '' }}</h3>
              <code class="muted">{{ requestType || (params.length ? 'Query' : '') }}</code>
            </div>
            <dl v-if="params.length">
              <div v-for="param in params" :key="param.name">
                <dt>
                  <code>{{ param.name }}</code
                  ><small v-if="param.required">必填</small>
                </dt>
                <dd>
                  <code>{{ typeLabel(param.schema) }}</code
                  >{{ param.description }}
                  <span v-if="param.schema.default !== undefined" class="muted"
                    >默认 {{ JSON.stringify(param.schema.default) }}</span
                  >
                </dd>
              </div>
            </dl>
            <p v-else class="muted">无需参数。</p>
          </section>
          <section>
            <h3>请求示例</h3>
            <p v-if="current['x-requires-confirmation']" class="caution">
              需先获得明确授权，再将示例中的占位符替换为本机基址和实际参数。禁止自动重试。
            </p>
            <div class="snippet">
              <div><span>cURL · Bash</span><button @click="copy(curl)">复制 cURL</button></div>
              <pre>{{ curl }}</pre>
            </div>
            <div v-if="requestType === 'application/json'" class="snippet">
              <div>
                <span>请求体 · JSON</span><button @click="copy(json(request.example))">复制 JSON</button>
              </div>
              <pre>{{ json(request.example) }}</pre>
            </div>
          </section>
          <section>
            <div class="toolbar split">
              <h3>返回结果</h3>
              <code class="muted">HTTP 200 · {{ responseType }}</code>
            </div>
            <p>{{ success.description }}</p>
            <div v-if="sample !== undefined" class="snippet">
              <div>
                <span>响应示例</span
                ><button @click="copy(typeof sample === 'string' ? sample : json(sample))">复制响应</button>
              </div>
              <pre>{{ typeof sample === 'string' ? sample : json(sample) }}</pre>
            </div>
          </section>
          <section>
            <h3>常见错误</h3>
            <div v-for="[status, error] in errors" :key="status" class="error-row">
              <code>{{ status === 'default' ? 'SSE' : status }}</code
              ><span>{{ error.description }}</span>
            </div>
          </section>
        </article>
      </div>
    </template>
    <el-dialog
      :model-value="!!manualText"
      title="浏览器未允许复制，请手动复制"
      width="600px"
      @close="manualText = ''"
    >
      <textarea
        :value="manualText"
        rows="9"
        readonly
        aria-label="待复制内容"
        @focus="$event.target.select()"
      />
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.docs {
  overflow-wrap: anywhere;
}
.notice {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 36px 18px;
  flex-wrap: wrap;
}
.intro {
  padding: 14px 20px;
  margin-bottom: 18px;
  summary {
    font-weight: 600;
    cursor: pointer;
  }
  summary::marker {
    color: var(--accent);
  }
  code {
    color: var(--muted);
    font-size: 13px;
    font-weight: 400;
    margin-left: 12px;
  }
  p {
    white-space: pre-line;
    margin: 12px 0;
    line-height: 1.9;
  }
}
.reference {
  display: grid;
  grid-template-columns: 246px minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}
.catalog {
  position: sticky;
  top: 82px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 100px);
}
.links {
  overflow-y: auto;
  margin: 8px -6px -4px;
  padding: 0 6px 6px;
  h3 {
    color: var(--muted);
    font-size: 12px;
    margin: 14px 8px 6px;
  }
  small {
    margin-left: 4px;
    font-weight: 400;
  }
  a {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px;
    border-radius: 8px;
  }
  a:hover {
    background: var(--soft);
  }
  .selected {
    color: var(--accent);
    background: var(--subtle);
    font-weight: 600;
  }
}
.mobile-pick {
  display: none;
}
.verb {
  color: var(--accent);
  font: 700 12px var(--mono);
  min-width: 34px;
}
.POST {
  color: #415aa5;
}
.detail {
  padding: clamp(18px, 2vw, 32px);
}
.detail h2 {
  font-size: 20px;
}
.split {
  justify-content: space-between;
  gap: 6px;
}
.path {
  background: var(--soft);
  border-radius: 8px;
  padding: 12px 14px;
  margin: 14px 0;
  code {
    font-size: 15px;
    font-weight: 600;
  }
  small {
    margin-left: auto;
    color: var(--accent);
  }
  .verb {
    font-size: 14px;
  }
}
.detail .caution,
dt small {
  color: #96540c;
}
section {
  margin-top: 22px;
  padding-top: 20px;
  border-top: 1px solid var(--line);
  p {
    margin-top: 8px;
  }
  code {
    font-size: 13px;
  }
}
dl {
  margin: 10px 0 0;
}
dl > div {
  display: grid;
  grid-template-columns: minmax(145px, 24%) 1fr;
  gap: 12px;
  padding: 12px 0;
}
dl > div + div {
  border-top: 1px solid var(--line);
}
dt code {
  font-weight: 600;
}
dt small {
  margin-left: 8px;
}
dd {
  margin: 0;
}
dd code {
  color: var(--muted);
  background: var(--soft);
  padding: 2px 5px;
  margin-right: 6px;
  border-radius: 4px;
}
.snippet {
  margin-top: 12px;
  border-radius: 10px;
  background: #182c28;
  color: #e2f4ed;
  > div {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 9px 16px;
    border-bottom: 1px solid #ffffff20;
    color: #b4cbc5;
    font-size: 12px;
  }
  button {
    color: #ace9d8;
    padding: 2px;
  }
  button:hover {
    text-decoration: underline;
  }
  pre {
    white-space: pre-wrap;
    padding: 16px;
    font-size: 13px;
    line-height: 1.7;
  }
}
.error-row {
  display: flex;
  gap: 14px;
  align-items: baseline;
  margin-top: 10px;
}
.error-row code {
  color: var(--danger);
  font-weight: 600;
}
textarea {
  width: 100%;
  font-family: var(--mono);
}
@media (max-width: 980px) {
  .reference {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .catalog {
    position: static;
    flex-direction: row;
    align-items: center;
    gap: 12px;
    padding: 12px;
  }
  .links {
    display: none;
  }
  .mobile-pick {
    display: block;
    border-radius: 8px;
    padding: 5px;
    background: white;
    border: 1px solid var(--line);
    min-width: 44%;
  }
}
@media (max-width: 600px) {
  .catalog {
    flex-direction: column;
    align-items: stretch;
    gap: 8px;
  }
  .intro {
    margin-bottom: 12px;
    padding: 12px;
  }
  .intro code {
    display: block;
    margin: 4px 0 0;
  }
  dl > div {
    grid-template-columns: minmax(0, 1fr);
    gap: 4px;
  }
  .path small {
    margin-left: 0;
  }
  .btn {
    font-size: 13px;
    padding-inline: 10px;
    gap: 5px;
  }
}
</style>
