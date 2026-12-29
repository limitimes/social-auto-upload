# social-auto-upload · 多平台自媒体发布工作台

![Python](https://img.shields.io/badge/Python-3.10--3.13-3776AB?logo=python&logoColor=white)
![Web](https://img.shields.io/badge/Web-Vue_3_%2B_Flask-007461)
![OpenAPI](https://img.shields.io/badge/OpenAPI-3.1-007461)
[![License](https://img.shields.io/badge/License-MIT-blue)](./LICENSE)

在本机管理多个平台的账号和素材，把同一批视频分配给不同账号，核对后再提交。也可以让 AI Agent 通过本地 API 读取素材清单、准备发布任务，或使用 `sau` 命令行处理文章和图文。

[limitimes/social-auto-upload](https://github.com/limitimes/social-auto-upload) 基于 [dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload) 开发，重构了中文 Web 工作台，增加了 Agent 接口文档和 Python 3.13 支持，保留上游 CLI 和 Skills。

[界面预览](#界面预览) · [启动工作台](#启动工作台) · [首次使用](#首次使用) · [接入 AI Agent](#接入-ai-agent) · [CLI 与 Skill 平台表](#功能特性) · [命令示例](#快速开始) · [许可证](./LICENSE)

| 入口 | 适用场景 | 范围 |
| --- | --- | --- |
| Web 工作台 | 可视化管理账号、预览素材、编排和核对视频任务 | 抖音、微信视频号、小红书、快手 |
| 本地 HTTP API | 让本机 Agent 或脚本使用工作台里的账号和素材 | 与工作台共享数据库，提供 OpenAPI 3.1 和 `llms.txt` |
| `sau` CLI 与 Skills | 自动化脚本、更多平台、文章和图文 | 详见[平台能力表](#功能特性)，账号文件与 Web 分开管理 |

## 界面预览

工作台汇总四个平台的账号状态、最近上传的素材和存储用量。以下截图来自当前 Web 版，账号和素材均为演示数据。

![SAU 工作台：账号概览、最近素材与平台接入状态](./media/show/sau-dashboard.png)

<details>
<summary>账号管理与素材库：按平台筛选账号、浏览素材缩略图</summary>

![账号管理：按平台筛选账号并查看登录状态](./media/show/sau-accounts.png)

![素材库：按类型筛选、预览和管理图片](./media/show/sau-materials.png)

</details>

<details>
<summary>发布中心：选择账号、编排视频并核对视频号草稿</summary>

![发布中心：视频、标题、话题、草稿模式和任务核对](./media/show/sau-publish.png)

</details>

<details>
<summary>API 文档与关于 SAU：查看接口参数、Agent 接入说明和项目入口</summary>

![API 文档：查看发布接口的请求参数与操作提示](./media/show/sau-api.png)

![关于 SAU：操作指南、本机数据说明与项目仓库入口](./media/show/sau-about.png)

</details>

## 启动工作台

以下示例适用于 Windows PowerShell。准备 Git、Python 3.13、[uv](https://docs.astral.sh/uv/)、Node.js 22（含 npm）和 Google Chrome。项目支持 Python 3.10–3.13。只使用命令行可跳转到 [CLI 安装说明](./docs/install.md)。

### 1. 首次安装

```powershell
git clone https://github.com/limitimes/social-auto-upload.git
cd social-auto-upload
if (!(Test-Path .\conf.py)) { Copy-Item .\conf.example.py .\conf.py }
uv sync --locked --extra web --python 3.13
npm.cmd --prefix .\sau_frontend install --no-audit --no-fund
New-Item -ItemType Directory -Force -Path cookiesFile,videoFile,uploadFile | Out-Null
Push-Location .\db
try { ..\.venv\Scripts\python.exe .\createTable.py } finally { Pop-Location }
```

在 `conf.py` 中将 `LOCAL_CHROME_PATH` 改为实际的 Chrome 路径，例如 `"C:/Program Files/Google/Chrome/Application/chrome.exe"`。如果留空，Web 登录使用 Playwright 自带的浏览器，需先执行 `.\.venv\Scripts\python.exe -m playwright install chromium`。CLI 的 Patchright 浏览器安装见[安装说明](./docs/install.md)。

数据库脚本使用相对路径，必须在 `db/` 下运行。已有安装无需重新建库或覆盖 `conf.py`。更新依赖时保留 `--extra web`，否则 `uv sync` 可能移除 Web 依赖。

### 2. 运行服务

在仓库根目录打开两个 PowerShell 终端。先启动后端：

```powershell
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m flask --app sau_backend:app run --host 127.0.0.1 --port 5409 --no-reload --no-debugger
```

在第二个终端启动前端：

```powershell
$env:VITE_USE_MOCK = 'false'
npm.cmd --prefix .\sau_frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

打开 [工作台](http://127.0.0.1:5173/)。前端把 `/api` 请求转发到 `127.0.0.1:5409`。若显示未连接，先检查[后端文档](http://127.0.0.1:5409/openapi.json)能否打开。修改 Python 代码后需重启后端；停止服务时在两个终端分别按 `Ctrl+C`。

## 首次使用

1. **添加账号**：进入[账号管理](http://127.0.0.1:5173/#/account-management)，选择平台，输入本地备注名，获取二维码。抖音、小红书会打开独立的 Chrome 窗口，请在该窗口完成本人验证。小红书二维码未同步时，可直接在弹出的官方窗口登录；另开浏览器登录不会同步到工作台。若平台明确拒绝登录，按官方提示处理，不要反复重试。
2. **准备素材**：在[素材库](http://127.0.0.1:5173/#/material-management)拖入文件，预览视频后选择「发视频」。后端单次请求上限为 160 MiB，包含表单开销。
3. **核对任务**：在[发布中心](http://127.0.0.1:5173/#/publish-center)确认平台、账号、视频顺序、标题、话题和时间。支持批量串行提交；仅视频号支持草稿。首次测试可在核对页取消，避免实际发布。
4. **确认结果**：「已提交」不代表平台已审核或公开展示。若连接中断或结果待核实，先到平台后台查证，再决定是否重试。

> **仅限可信本机使用。** 工作台没有面向公网的身份认证。请勿把两个端口暴露到公网或共享网络。`conf.py`、`db/database.db`、`cookiesFile/`（Web 会话）、`cookies/`（CLI 会话）、`videoFile/` 和 `uploadFile/` 是本地数据，不要提交、转发或粘贴到聊天中。

## 接入 AI Agent

启动本地服务后，打开 [API 文档](http://127.0.0.1:5173/#/api-docs)，可按接口搜索参数、查看示例或复制给 Agent。脚本直接访问后端，无需添加 `/api` 前缀：

| 地址 | 用途 |
| --- | --- |
| [GET /llms.txt](http://127.0.0.1:5409/llms.txt) | 先读调用规则、平台编号、敏感操作和结果判定 |
| [GET /openapi.json](http://127.0.0.1:5409/openapi.json) | 获取接口定义、参数、返回结构和操作副作用 |
| `GET /getAccounts`、`GET /getFiles` | 只读列出本地账号与素材，不触发平台登录 |

可交给本机 Agent 的只读示例：

> 先阅读 `http://127.0.0.1:5409/llms.txt` 和 `/openapi.json`。只统计各平台的账号数和可用视频数，不输出凭据或会话文件名，不校验账号、不上传、不发布。

不要仅凭 HTTP 方法判断操作是否只读：`GET /login` 会启动登录，`GET /getValidAccounts` 会联网并更新状态。登录、凭据导入导出、删除、上传和发布前需本人确认；不要自动重试写操作。

## 💡功能特性

下表列出 **CLI 和 Skill** 的平台能力，不代表 Web 工作台已接入全部平台。

| 平台 | 登录/账号准备 | 视频 | 文章 | 图文 | 定时发布 | CLI | Skill | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 抖音 | ✅ | ✅ | - | ✅ | ✅ | ✅ | ✅ | 视频与图文发布 |
| Bilibili | ✅ | ✅ | - | - | ✅ | ✅ | ✅ | 视频发布；运行时自动准备 `biliup` |
| 小红书（浏览器版） | ✅ | ✅ | - | ✅ | ✅ | ✅ | ✅ | 视频与图文发布 |
| 快手 | ✅ | ✅ | - | ✅ | ✅ | ✅ | ✅ | 视频与图文发布 |
| 视频号 | ✅ | ✅ | - | - | ✅ | ✅ | ✅ | 视频发布 |
| 百家号 | ✅ | ✅ | - | - | - | ✅ | ✅ | 视频发布 |
| 大鱼号 | ✅ | ✅ | ✅ | - | ✅ | ✅ | ✅ | [视频发布](./docs/dayu.md)；[文章发布](./docs/dayu-article.md)支持 HTML/Markdown/TXT、正文图片和封面 |
| 支付宝生活号 | ✅ | ✅ | - | - | - | ✅ | ✅ | 视频发布 |
| 微博 | ✅ | ✅ | - | - | - | ✅ | ✅ | 视频标题最多 30 字 |
| 虎扑 | ✅ | ✅ | - | - | - | ✅ | ✅ | 视频标题 4–40 字 |
| TikTok | ✅ | ✅ | - | - | ✅ | - | ✅ | Chrome 版实现；没有 `sau` CLI |
| 雪球 | ✅ | - | ✅ | - | - | ✅ | ✅ | [长文与配图](./docs/xueqiu.md)：支持 HTML/Markdown/TXT、正文图片和封面 |
| YouTube | ✅ | ✅ | - | - | 开发中 | ✅ | ✅ | 视频发布 |
| 知乎 | ✅ | ✅ | ✅ | - | 实验性 | ✅ | ✅ | [文章与视频发布](./skills/zhihu-upload/SKILL.md)，文章支持正文位置配图 |
| 微信公众号 | ✅ | - | ✅ | - | - | ✅ | ✅ | [图文发布](./skills/wechat-upload/SKILL.md)：标题、摘要、封面、正文位置配图；发表末步需管理员扫码验证 |
| Facebook | ✅ | ✅ | - | ✅ | - | ✅ | ✅ | 支持作品查询、移至回收站及永久删除 |
| Facebook Page | ✅ | ✅ | - | ✅ | ✅ | ✅ | ✅ | 支持视频与图文定时发布、查询和取消定时 |
| Instagram | ✅ | ✅ | - | ✅ | - | ✅ | ✅ | 支持 Reels、单图与轮播 |

`✅` 表示支持，`-` 表示不适用或未提供；`开发中`、`实验性` 不计入稳定能力。文章正文可以包含图片，与独立图文发布分列。

### 按内容形态

| 内容形态 | 平台与入口 |
| --- | --- |
| 视频 | 抖音、快手、小红书、Bilibili、视频号、百家号、大鱼号、知乎、YouTube 等；CLI 示例见下方和[CLI 使用说明](./docs/CLI.md) |
| 文章 | 大鱼号[文章发布](./docs/dayu-article.md)、雪球[长文与配图](./docs/xueqiu.md)、知乎[文章发布](./skills/zhihu-upload/SKILL.md#文章)、微信公众号[图文发布](./skills/wechat-upload/SKILL.md#图文发布) |
| 图文 | 抖音、快手、小红书、Facebook、Facebook Page、Instagram；CLI 示例见[CLI 使用说明](./docs/CLI.md) |

文章主题预览及 Markdown 转 HTML：见 [文章文件与主题渲染](./docs/article.md)。内置 `default/grace/simple/modern/plain` 主题；大鱼号可直接接收 Markdown，并将主题转换为保留文字颜色、背景和近似字号的兼容排版，圆角和精确间距等效果可能与本地预览不同。

## 💾安装指南

### 自己上手使用
普通用户可按以下文档安装和更新：

- [安装说明](./docs/install.md)
- [更新说明](./docs/update.md)


### AI Agent

若使用 `OpenClaw`、`Codex` 或 `Claude Code` 安装和操作本项目，可将仓库与启动提示词一并交给 Agent：

- [Agent Bootstrap Prompt](./docs/agent-bootstrap.md)

它会引导 Agent：

- 优先按当前主线安装项目
- 优先使用 `uv`、`sau` CLI 和 `skills/`
- 先验证 `bilibili`、`douyin`、`kuaishou`、`xiaohongshu` 四个平台入口是否可用


相关入口：

- [CLI 使用说明](./docs/CLI.md)
- [Agent Bootstrap Prompt](./docs/agent-bootstrap.md)
- 跨平台总入口：[social-auto-upload](./skills/social-auto-upload/SKILL.md)
- 各平台 Skill：[抖音](./skills/douyin-upload/SKILL.md)、[Bilibili](./skills/bilibili-upload/SKILL.md)、[小红书](./skills/xiaohongshu-upload/SKILL.md)、[快手](./skills/kuaishou-upload/SKILL.md)、[视频号](./skills/tencent-upload/SKILL.md)、[百家号](./skills/baijiahao-upload/SKILL.md)、[大鱼号](./skills/dayu-upload/SKILL.md)、[支付宝生活号](./skills/alipay-upload/SKILL.md)、[微博](./skills/weibo-upload/SKILL.md)、[虎扑](./skills/hupu-upload/SKILL.md)、[TikTok](./skills/tiktok-upload/SKILL.md)、[雪球](./skills/xueqiu-upload/SKILL.md)、[YouTube](./skills/youtube-upload/SKILL.md)、[知乎](./skills/zhihu-upload/SKILL.md)、[微信公众号](./skills/wechat-upload/SKILL.md)、[Facebook](./skills/facebook-upload/SKILL.md)、[Facebook Page](./skills/meta-upload/SKILL.md)、[Instagram](./skills/instagram-upload/SKILL.md)
- [本分支 Web 工作台](#启动工作台) · [本地 API](#接入-ai-agent)

#### Skill 分发与市场

仓库提供一个跨平台总入口和 18 个平台 Skill。分发渠道和新增平台检查清单见 [Skill 分发说明](./docs/skill-distribution.md)。

从本分支安装总入口，或按需安装单个平台：

```bash
npx skills add limitimes/social-auto-upload --skill social-auto-upload
npx skills add limitimes/social-auto-upload --skill douyin-upload
```

将 `douyin-upload` 换成总入口或其他平台目录名。各目录对应关系、市场上架方式和状态见 [Skill 分发说明](./docs/skill-distribution.md)；`sau skill install` 不是本项目提供的命令。


## 🏁快速开始

### 方式 1：使用 CLI

先按上方平台能力表确认支持范围，再选择下面的内容类型。视频、文章和图文分别使用独立发布命令；文章中的配图仍属于文章正文。

#### 账号准备

每个平台先登录一次，再检查会话。`--account` 是你给本地会话取的名字，例如 `creator`，用于区分多个账号。

```bash
sau douyin login --account creator
sau douyin check --account creator
# 换成 dayu、xueqiu、zhihu、wechat 等平台名称即可；具体登录要求见对应文档。
```

#### 视频

按平台选择 `upload-video`：

| 平台 | 平台参数 | 发布说明 |
| --- | --- | --- |
| 抖音、快手、小红书 | `douyin`、`kuaishou`、`xiaohongshu` | [CLI 参数](./docs/CLI.md) |
| Bilibili、视频号 | `bilibili`、`tencent` | [CLI 参数](./docs/CLI.md) |
| 百家号、大鱼号 | `baijiahao`、`dayu` | [大鱼号视频](./docs/dayu.md)、[CLI 参数](./docs/CLI.md) |
| 支付宝生活号、微博、虎扑 | `alipay`、`weibo`、`hupu` | [CLI 参数](./docs/CLI.md) |
| YouTube | `youtube` | [CLI 参数](./docs/CLI.md) |
| 知乎 | `zhihu` | [文章与视频发布](./skills/zhihu-upload/SKILL.md) |
| Facebook、Facebook Page、Instagram | `facebook`、`facebook-page`、`instagram` | [CLI 参数](./docs/CLI.md) |

```bash
sau douyin upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介"
sau kuaishou upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介"
sau xiaohongshu upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介"
sau bilibili upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --tid 249
sau tencent upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --tags tag1,tag2
sau baijiahao upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --tags tag1,tag2
sau alipay upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --tags tag1,tag2
sau weibo upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --tags tag1,tag2
sau hupu upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --tags tag1,tag2
sau youtube upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --tags tag1,tag2 --playlist "我的系列" --visibility public
sau zhihu upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --originality original --category "教育" --video-mark "内容无需标注"
sau facebook upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --tags Facebook,测试
sau facebook-page upload-video --account <account_name> --file videos/demo.mp4 --title "示例标题" --desc "示例简介" --page "我的 Page"
```

#### 文章

文章使用 `upload-article`，正文来自文件，图片应写在原稿对应段落中。支持平台分别如下：

| 平台 | 正文与说明 |
| --- | --- |
| 大鱼号 | HTML / Markdown / TXT、正文插图及封面，见[文章发布](./docs/dayu-article.md) |
| 雪球 | HTML / Markdown / TXT、正文原位置配图及独立封面，见[长文发布](./docs/xueqiu.md) |
| 知乎 | HTML / Markdown / TXT、正文原位置配图，见[文章发布](./skills/zhihu-upload/SKILL.md#文章) |
| 微信公众号 | HTML / Markdown / TXT、摘要、作者、独立封面与正文原位置配图，见[图文发布](./skills/wechat-upload/SKILL.md#图文发布)；发表末步需管理员扫码验证 |

```bash
sau dayu upload-article --account creator --title "如何阅读作品数据面板" --content-file examples/dayu_article.html --source "无需标注" --cover-indices 1
sau xueqiu upload-article --help
sau zhihu upload-article --account creator --title "文章标题" --content-file examples/article.md
sau wechat upload-article --account creator --title "文章标题" --content-file examples/article.md --digest "一句话摘要"
```

#### 图文

图文指独立图片帖、轮播或图片笔记，使用 `upload-note`；支持抖音、快手、小红书、Facebook、Facebook Page 和 Instagram。

```bash
sau douyin upload-note --account <account_name> --images videos/1.png videos/2.png --title "图文标题" --note "图文正文"
sau kuaishou upload-note --account <account_name> --images videos/1.png videos/2.png videos/3.png --title "图文标题" --note "图文正文"
sau xiaohongshu upload-note --account <account_name> --images videos/1.png videos/2.png videos/3.png --title "图文标题" --note "图文正文"
sau facebook-page upload-note --account <account_name> --images images/1.jpg --title "Page 图文" --note "正文" --page "我的 Page" --schedule "2026-10-21 10:30" --result .local/page-result.json
sau facebook upload-note --account creator --images images/1.jpg images/2.jpg --title "图片帖" --note "正文"
sau instagram upload-note --account creator --images images/1.jpg images/2.jpg --title "图片轮播" --note "正文"
```

知乎的 `--account` 是本地会话别名，不要求和展示名一致；登录时程序直接读取页面当前身份并保存绑定信息。

Facebook、Facebook Page 和 Instagram 默认使用系统网络直连。网络环境需要代理时，给对应命令显式添加 `--proxy "代理地址"`，或设置 `SAU_FACEBOOK_PROXY`、`SAU_FACEBOOK_PAGE_PROXY`、`SAU_INSTAGRAM_PROXY`；传 `--proxy ""` 可忽略环境变量并直连。

> YouTube 说明：登录是交互式的（Google 账号，浏览器里完成，无二维码）。这里走浏览器自动化而不是官方 API，
> 是因为**未通过 Google 合规审核的 API 项目上传的视频会被强制锁为私享、无法改公开**，对个人/单频道不实用；
> 浏览器自动化没有此限制，可直接发布公开视频，也与本项目其它平台的 cookie 方案一致。
> `--playlist` 适合连载/系列追更；`--visibility` 可选 `public`/`unlisted`/`private`。
> 上传会**等进度到 100% 再点发布**（浏览器上传靠窗口开着传，传一半就发布会被掐断卡在中途）。
> youtube.com 被墙的地区：在 `conf.py` 设 `YT_PROXY = "http://127.0.0.1:7890"`（chromium 不吃系统代理，需显式指定）。

Markdown 主题文章首次使用需要 Node.js 22+，先准备渲染依赖，再发布：

```bash
sau article setup
sau article render --content-file examples/article.md --theme modern --output output/article.html
sau dayu upload-article --account <account_name> --title "如何阅读作品数据面板" --content-file examples/article.md --theme modern --source "无需标注" --cover-indices 1
```

`sau article render` 只生成本地 HTML；`sau dayu upload-article` 会实际发表，平台确认发表后即返回成功，不等待审核。HTML/TXT 输入不需要 Node.js，也不使用 `--theme`。大鱼号视频参数和文章格式限制分别见 [视频说明](./docs/dayu.md)、[文章说明](./docs/dayu-article.md)。

补充说明：

- `creator` 之类的名字只是示例值，真正含义是 `account_name`
- 一个 `account_name` 对应一个账号文件，可以准备多个账号，也可以按账号名并发执行任务
- 抖音视频发布若触发短信二次验证，程序会优先读取项目根目录下的 `verify_code.txt`；如果你是在本地交互式终端手动运行 CLI，也可以直接按终端提示输入验证码
- 浏览器平台统一约定：
- 视频使用 `title + desc + tags`
- 抖音、快手、小红书的图片笔记使用 `title + note + tags`
- 大鱼号文章使用 `title + content-file + source`，正文保存在 HTML、Markdown 或 TXT 文件中
- Bilibili CLI 不要求用户手动安装 `biliup`
- 首次运行相关命令时，程序会自动下载 `biliup`
- 后续运行会自动检查上游 release 并更新
- Bilibili 登录建议由用户自己在本地真实终端里执行；如果终端二维码显示不完整，可以直接打开当前目录下的 `qrcode.png` 扫码

### 方式 2：使用 examples

`examples/` 目录里同时存在两类脚本：

- 当前主线 CLI 包装示例
- 历史直连 uploader 示例

对抖音、快手、小红书、Bilibili 来说，当前主线优先使用上面的 `sau ...` CLI。
下面这些脚本主要是历史直连 uploader 示例或调试入口：

- `examples/upload_to_douyin.py`
- `examples/upload_video_to_bilibili.py`
- `examples/upload_to_kuaishou.py`
- `examples/upload_video_to_tencent.py`
- `examples/upload_video_to_baijiahao.py`
- `examples/get_alipay_cookie.py`
- `examples/test_alipay_upload.py`
- `examples/upload_video_to_tiktok.py`
- `examples/upload_video_to_xiaohongshu.py`

## 📃详细文档

安装、更新和平台参数见仓库内对应文档：[安装说明](./docs/install.md)、[更新说明](./docs/update.md)、[CLI 使用说明](./docs/CLI.md)。产品介绍与社区信息见 [social-auto-upload 文档站](https://sap-doc.nasdaddy.com/)。

## 🤝贡献指南

欢迎各种形式的贡献，包括但不限于：

-   提交 Bug报告 和 Feature请求。
-   改进代码、文档。
-   分享使用经验和教程。

如果您希望贡献代码，请遵循以下步骤：

1.  Fork 本仓库。
2.  创建一个新的分支 (`git checkout -b feature/YourFeature` 或 `bugfix/YourBugfix`)。
3.  提交您的更改 (`git commit -m 'Add some feature'`)。
4.  Push到您的分支 (`git push origin feature/YourFeature`)。
5.  创建一个 Pull Request。

提交代码或常规文档前，请确认您有权提交相关内容，并同意这些贡献按照本项目的 MIT License 发布。`skills/` 下的 Skill 按各自 frontmatter 声明为 MIT-0；提交第三方内容时，请同时说明来源及其适用的许可证。

新增或修改平台时，请在同一个 PR 更新 CLI 能力表、对应平台 Skill 和分发目录；缺少 CLI 的平台也要说明实际调用入口。GitHub PR 模板包含逐项检查清单，避免实现完成后漏掉 Skill 发布材料。

## 上游项目贡献者

<a href="https://github.com/dreammis/social-auto-upload/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=dreammis/social-auto-upload" />
</a>


## 🙏致谢

本项目的 Bilibili 上传能力基于开源项目 `biliup` 的能力进行接入与封装。
感谢 `biliup` 项目及其贡献者提供的基础能力：

- https://github.com/biliup/biliup

本项目依赖的第三方组件和运行时工具仍受其各自许可证约束。下游发行或集成本项目时，请同时检查并保留相关第三方组件要求的版权、许可证和 NOTICE 声明。

## 📜许可证

仓库主体采用 [MIT License](LICENSE)。纳入版本控制的 Agent Skills 按各自 `SKILL.md` frontmatter 中声明的许可证发布；当前 18 个产品 Skill 为 MIT-0，以便在要求该许可证的平台分发。该范围不改变仓库其余代码的 MIT License。

## ⭐Star-History

> 如果这个项目对您有帮助，请给一个 ⭐ Star 以表示支持！




[![Star History Chart](https://star-history.dera.page/svg?repos=limitimes/social-auto-upload&type=Date)](https://star-history.dera.page/#limitimes/social-auto-upload&Date)
