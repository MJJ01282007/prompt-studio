# 提示词工坊 Prompt Workshop

给**短视频 / AI 绘图创作者**用的本地提示词工作台。你把剧本丢进来，它按步骤拆成「角色 / 场景 / 道具 / 特效 / 分镜」的提示词，每一步调用大模型生成结构化结果，自动质检不合格的重写一次，最后统一进资产库，一键复制去画图。

纯本地跑，数据只存在你自己的 SQLite 里。电脑开服务，同一 WiFi 下手机浏览器直接用（可以加到主屏当 App），带一个可选的安卓壳。

![界面](docs/screenshot.png)

---

## 它解决什么问题

做 AI 短剧的人都有这个流程：读剧本 → 想每个角色长什么样 → 写提示词 → 出图 → 发现风格不统一 → 全部重来。反复在聊天窗口里复制粘贴，一集下来几十条提示词散在微信里，下一次要改又找不到。

这个工具做的事：

- **项目制**：一个短剧一个项目，填一次风格（比如「2D 国漫赛璐璐」）和比例（9:16 / 16:9），后面所有提示词自动带上，风格不跑偏。
- **步骤化**：22 个内置模板按「提取 → 生成 → 润色」分阶段，点一步填一个空，不用记提示词怎么写。
- **串联**：点传 12 步这种长链路，上一步结果可以一键填进下一步输入框。
- **自动质检**：结构化输出会校验字段完整性，缺项自动回炉重写一次。
- **资产库**：按角色 / 场景 / 道具 / 特效 / 分镜分类，每条能单独复制、编辑、删除。

## 快速开始

```bash
# 1. 装依赖（只用标准库 + 无第三方依赖，Python 3.9+）
python --version

# 2. 复制配置模板，填你自己的 API Key
cp config.example.json config.json

# 3. 启动
python app.py            # 默认 0.0.0.0:8000
```

Windows 下双击 `启动.cmd` 就行（用 `pythonw` 起，窗口最小化，自动开浏览器）。想看报错就用 `调试启动.cmd`。

手机访问：电脑上打开工作坊 → 右下角「设置」→ 里面写着「手机访问地址」，形如 `http://192.168.1.10:8000`，手机连同一个 WiFi 输入即可。Chrome 右上角菜单 →「添加到主屏幕」就能全屏当 App 用。

> 第一次启动 Windows 防火墙会弹「是否允许访问网络」——勾**专用网络**并允许，否则手机连不上。

## 配置

`config.json`：

```json
{
  "api_key": "sk-你的key",
  "base_url": "https://api.deepseek.com/v1",
  "model_pro": "deepseek-chat",
  "model_flash": "deepseek-chat",
  "port": 8000,
  "temperature": 0.75,
  "max_tokens": 8000,
  "timeout": 300
}
```

任何 **OpenAI 兼容**接口都能用（DeepSeek、通义、Kimi、本地 Ollama / vLLM 都行），改 `base_url` 和模型名即可。`model_pro` 用于长文本重活，`model_flash` 用于短问答。

## 目录结构

```
app.py             HTTP 服务 + 路由（标准库 ThreadingHTTPServer，无框架）
db.py              SQLite 封装：project / script / asset / prompt_run / template
llm.py             OpenAI 兼容调用（urllib，无 SDK）
qa.py              结构化输出质检 + 自动重写
extract.py         剧本抽取（docx / pdf / txt → 纯文本）
tpl_seed.py        22 个内置模板的种子数据
gen_icon.py        图标生成
test_e2e.py        端到端自测
static/            前端（原生 JS + CSS，PWA manifest，无构建步骤）
android/           安卓壳：WebView 包一层，build.ps1 一键出 APK
使用说明.md         面向使用者的完整说明
```

## 模板

内置 22 个，分三类：

| 阶段 | 干什么 |
|---|---|
| 提取 | 直接吃剧本，不用手填：角色提取（三段式：头部 / 服装 / 体态，强制补下装鞋履层，带负面词）、场景提取（空镜头描述，时间光影 + 陈设 + 空间尺度，禁止出现人和文字）、道具提取（静物特写，材质 + 状态 + 光影，禁止出现手和人）、特效提取 |
| 生成 | 按角色 / 场景 / 道具出正向提示词、负面提示词、分镜构图 |
| 润色 | 风格统一、术语替换、去歧义、机翻腔清理 |

模板存在 `template` 表里，可以在界面上改，也可以直接往 `tpl_seed.py` 里加。

## 安卓壳

```powershell
cd android
powershell -ExecutionPolicy Bypass -File build.ps1
```

需要本机有 Android SDK + JDK。壳只做两件事：全屏 WebView 打开你的服务地址、处理返回键。不想折腾就用浏览器的「添加到主屏幕」，体验差不多。

## 关于数据

- `workshop.db` 是你的库，**不随仓库发布**（`.gitignore` 已排除）。
- 仓库里不带任何 API Key，`config.example.json` 只有占位符。
- 服务默认监听 `0.0.0.0`，方便手机连；只想本机用就改成 `127.0.0.1`（`app.py` 末尾的 `HOST`）。

## License

MIT
