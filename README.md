# prompt-studio · 提示词流水线工坊

把一份长文本（小说 / 剧本 / 大纲 / 分镜表 / 产品文案）拆成一条条可执行的生成提示词，统一风格、统一命名、可回溯修改——本质是一个带数据库和质检的提示词项目管理器，具体做什么内容的模板由你定。

纯本地运行，数据只存在你自己的 SQLite 文件里。电脑开服务，同一 WiFi 下手机浏览器即可使用（可添加到主屏当 App），另带一个可选的 Android WebView 壳。核心只用 Python 标准库，不需要装框架、不需要构建前端；只有导入 docx / pdf 时才需要可选的 `python-docx` / `PyPDF2`。

![界面](docs/screenshot.png)

---

## 它解决什么问题

长文本要变成一组能直接喂给绘图 / 视频模型的提示词，中间总有一堆重复劳动：逐个抠角色、场景、道具，反复复制风格前缀，改一处忘一处，最后几十条提示词散在各个聊天窗口里，想回溯找不到。

这个工具把这件事变成流水线：

- **项目制**：一个项目对应一份长文本，填一次风格（如「2D 国漫赛璐璐」）和画幅（9:16 / 16:9），之后所有提示词自动带上，不跑偏。
- **步骤化**：内置模板按「提取 → 拆解 → 生成 → 润色」分阶段，点一步填一个空，不用每次从零写提示词。
- **串联**：长链路流程里，上一步结果可一键填进下一步输入框。
- **自动质检**：结构化输出会校验字段完整性，缺项自动回炉重写一次。
- **资产库**：按角色 / 场景 / 道具 / 特效 / 分镜分类，每条能单独复制、编辑、删除，生成记录的模型与耗时也可回溯。

### 关于内置模板

内置模板是一套**短剧分镜模板**，用来演示流水线怎么跑：它假定输入是剧本文本，输出是角色 / 场景 / 道具 / 特效描述和镜头表。这套模板只是示例数据，不是这个工具的能力边界——换成你自己的模板同样能用，见下文「写自己的模板」。

## 快速开始

```bash
# 1. 确认 Python 版本（3.9+）
python --version

# 2. 复制配置模板，填你自己的 API Key
cp config.example.json config.json

# 3. 启动
python app.py            # 默认 0.0.0.0:8000
```

Windows 下双击 `启动.cmd`（用 `pythonw` 静默启动并自动开浏览器）；想看报错用 `调试启动.cmd`。

手机访问：电脑上打开工作台 → 右上角「设置」→ 里面写着「手机访问地址」，形如 `http://192.168.1.10:8000`，手机连同一个 WiFi 输入即可。Chrome 右上角菜单 →「添加到主屏幕」可全屏当 App 用。

> 第一次启动 Windows 会弹「是否允许访问网络」——勾**专用网络**并允许，否则手机连不上。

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

任何 **OpenAI 兼容**接口都能用（DeepSeek、通义、Kimi、本地 Ollama / vLLM 都行），改 `base_url` 和模型名即可。`model_pro` 用于长文本重活，`model_flash` 用于短问答。也可以在界面「设置」里改，改完立即生效。

## 目录结构

```
app.py             HTTP 服务 + 路由（标准库 ThreadingHTTPServer，无框架）
db.py              SQLite 封装：project / script / asset / prompt_run / template
llm.py             OpenAI 兼容调用（urllib，无 SDK）
qa.py              结构化输出质检 + 自动重写
extract.py         文档抽取（docx / pdf / txt → 纯文本，可选依赖 python-docx、PyPDF2）
tpl_seed.py        内置模板的种子数据
gen_icon.py        图标生成
test_e2e.py        端到端自测
static/            前端（原生 JS + CSS，PWA manifest，无构建步骤）
android/           Android 壳：WebView 包一层，build.ps1 一键出 APK
使用说明.md         面向使用者的完整说明
```

## 写自己的模板

模板不是写死在代码逻辑里的，它是一份「提示词正文 + 元数据」，存在数据库 `template` 表里，启动时由 `tpl_seed.py` 补种。所以有两条路：改数据库（界面里改），或改种子文件（随仓库分发）。

### 1. 数据结构：`tpl_seed.py` 里的 `TEMPLATES`

`tpl_seed.py` 顶部是 `TEMPLATES = [...]`，每个元素是一个 dict：

| 字段 | 必填 | 含义 |
|---|---|---|
| `key` | 是 | 模板唯一标识（英文短横线/下划线），数据库主键，不能重复 |
| `title` | 是 | 界面上显示的模板名 |
| `category` | 是 | 分组名，工作台左侧按它分组，顺序按首次出现 |
| `output` | 是 | `json`（结构化，会跑质检）或 `text`（自由文本） |
| `vars` | 是 | 需要用户填的变量，英文逗号分隔；这些名字会变成输入框 |
| `sort` | 是 | 排序值，小的在前 |
| `body` | 是 | 提示词正文，`{{变量名}}` 会在运行时替换 |

`body` 里可用的变量分两类：一类是 `vars` 声明的（用户手填，或点「填入上次结果」），一类是系统自动注入的：`{{剧本}}` `{{集数}}` `{{风格}}` `{{比例}}` `{{已有资产}}` `{{剧情}}` `{{故事情节}}` `{{推文文案}}` `{{场景与剧本}}`。没传值的变量渲染为空串。

### 2. 数据库里的模板表

```sql
CREATE TABLE template(
  key TEXT PRIMARY KEY,
  title TEXT, category TEXT, output TEXT,
  vars TEXT, body TEXT,
  sort INTEGER DEFAULT 0,
  is_custom INTEGER DEFAULT 0
);
```

`seed(db)` 只插入数据库中**不存在**的 `key`，已有同名 key 不覆盖——所以改 `tpl_seed.py` 不会冲掉用户在界面里改过的内容；想强制回滚，界面「模板库 → 恢复默认」会按 `TEMPLATES` 逐条 upsert。

### 3. 加第二套模板

在 `TEMPLATES` 末尾追加即可，`key` 用自己的前缀，`category` 用新分组名，这样会和内置的短剧模板并列显示：

```python
# tpl_seed.py 末尾，TEMPLATES 列表内追加
dict(key="novel_char", title="小说 · 人物小传", category="⑥ 小说流程", output="json",
     vars="文本,已有资产", sort=70, body="""【角色】你是小说人物设定师。只输出 JSON。

【输入】文本={{剧本}} 已有角色={{已有资产}} 风格={{风格}}

【任务】提取所有有名字或推动情节的人物，为每人写一段可视化外貌描述。
【输出】{"assets":[{"name":"","type":"char","desc_zh":"","negative":"","style_lock":"{{风格}}","ratio":"{{比例}}"}]}"""),
```

重启服务（`python app.py`）即自动入库。`{{剧本}}` 是系统变量名，即使你叫它「文本」，模板里仍写 `{{剧本}}` 才能吃到项目里的长文本；`vars="文本"` 只是界面上多一个手填框。如果想让模板完全自定义变量，就用 `vars` 里的名字，运行时从输入框取值。

### 4. 界面上切换

- **工作台**：左侧按 `category` 自动分组，点分类下的步骤即可切换模板；手机上是横向滑动标签。
- **模板库**：列出全部模板，点开可改标题 / 分类 / 输出类型 / 变量 / 正文并保存（存进数据库，`is_custom=1`）。
- 新增或修改后不需要改前端代码，刷新页面即可看到。

## 安卓壳

```powershell
cd android
powershell -ExecutionPolicy Bypass -File build.ps1
```

需要本机有 Android SDK + JDK。壳只做两件事：全屏 WebView 打开你的服务地址、处理返回键。不想折腾就用浏览器的「添加到主屏幕」，体验差不多。

## 关于数据

- 数据库文件名固定为 `workshop.db`，**不随仓库发布**（`.gitignore` 已排除）。文件名保留不改，是为了老用户升级后还能直接读到原来的数据；想换位置改 `db.py` 里的 `DB_FILE` 即可。
- 仓库里不带任何 API Key，`config.example.json` 只有占位符；`config.json` 已被 `.gitignore` 排除。
- 服务默认监听 `0.0.0.0`，方便手机连；只想本机用就把 `app.py` 的 `main()` 里 `ThreadingHTTPServer(('0.0.0.0', port), H)` 改成 `127.0.0.1`。
- 备份 = 复制 `workshop.db` 一个文件；换电脑 = 拷整个目录 + 装好 Python。

## 相关项目

同系列的独立小工具，每个都能单独用：

| 项目 | 干什么 |
| --- | --- |
| [prompt-lint](https://github.com/MJJ01282007/prompt-lint) | 提示词规则体检：风格冲突、要素缺失、否定堆叠、占位符 |
| [prompt-qa](https://github.com/MJJ01282007/prompt-qa) | 提示词可执行性检查：矛盾、说明性文字、重复词、超长句 |
| [doc-text-kit](https://github.com/MJJ01282007/doc-text-kit) | PDF/图片取字：文本层解析 + Windows OCR + 清洗 + 批量 |

本项目的定位：把长文本拆成结构化提示词（Flask + PWA + 安卓壳）。

## License

MIT
