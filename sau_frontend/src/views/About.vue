<template>
  <div class="page-head">
    <div>
      <h1>关于 SAU</h1>
      <p>social-auto-upload · 本地自媒体运营工作台</p>
    </div>
    <a
      class="btn"
      href="https://github.com/limitimes/social-auto-upload"
      target="_blank"
      rel="noopener noreferrer"
      >项目仓库<el-icon><TopRight /></el-icon
    ></a>
  </div>
  <article class="panel help">
    <header>
      <img src="/sau.svg" alt="" width="52" height="52" />
      <div>
        <h2>从账号接入到视频发布</h2>
        <p>Web 版支持抖音、视频号、小红书和快手。其他平台请查阅仓库中的 CLI 说明。</p>
      </div>
    </header>
    <router-link v-for="item in entries" :key="item.path" :to="item.path">
      <el-icon><component :is="item.icon" /></el-icon>
      <div>
        <h3>{{ item.title }}</h3>
        <p>{{ item.text }}</p>
      </div>
      <el-icon><ArrowRight /></el-icon>
    </router-link>
    <footer>
      <h3>本机数据与访问范围</h3>
      <p>
        素材保存在 videoFile，登录状态保存在 cookiesFile。会话文件等同于登录凭据，请勿发给 Agent
        或其他人。服务没有独立的用户鉴权，仅供本机使用，请勿映射到公网。
      </p>
      <p>Vue 3 · Element Plus · Pinia · Flask · Playwright · SQLite</p>
    </footer>
  </article>
</template>
<script setup>
const entries = [
  {
    path: '/account-management',
    icon: 'User',
    title: '接入账号',
    text: '选择平台并扫码授权。账号状态是上次记录；发布前可手动验证。'
  },
  {
    path: '/material-management',
    icon: 'FolderOpened',
    title: '管理素材',
    text: '上传多个视频或图片，按名称检索、预览原文件，再将视频带入发布中心。'
  },
  {
    path: '/publish-center',
    icon: 'Promotion',
    title: '核对发布',
    text: '逐项确认目标账号、视频和时间。任务提交不代表审核通过；结果未知时先在平台核对，避免重复发布。'
  },
  {
    path: '/api-docs',
    icon: 'Reading',
    title: '接入 AI Agent',
    text: '查看 Web 接口、OpenAPI 定义与 Agent 接入说明。所有外部写操作都需要明确授权。'
  }
]
</script>
<style scoped>
.help {
  padding: 0 clamp(16px, 3vw, 36px);
}
.help header,
.help a {
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 24px 0;
  border-bottom: 1px solid var(--line);
}
.help a:hover h3,
.help .el-icon {
  color: var(--accent);
}
.help .el-icon {
  font-size: 20px;
  flex-shrink: 0;
}
.help .el-icon:last-child {
  margin-left: auto;
  color: var(--muted);
  font-size: 14px;
}
.help footer {
  padding: 24px 0;
}
.help p {
  margin-top: 6px;
  color: var(--muted);
  overflow-wrap: anywhere;
}
.help footer p:last-child {
  margin-top: 20px;
  font-size: 12px;
}
</style>
