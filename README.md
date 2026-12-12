# 深度游 AI（deep-travel-ai）

一个以「深度游」为调性的旅行 AI，从最朴素的对话开始，逐个版本加能力。
定位是学习项目：每一版只加一个工程概念，代码保持能一口气读完。

**在线体验**：https://deep-travel-ai-94zi6gwbfvhvqdficsdrby.streamlit.app/

> 免费实例闲置会休眠，第一次打开等十几秒；它连的是我自己的模型额度，请轻点用。

## 当前进度：v1.1 服务化

**v1.1 已完成**：同一个大脑，换一副能上线的骨架——FastAPI 对外开 HTTP，Docker 打包环境，Redis 接管多用户记忆。三个关键词连起来是一件事：**让别人能用、让数据能活、让用户互不串号**。

- `api.py`：`POST /chat`、`GET /health`、`DELETE /session/{id}`、`/docs`；Pydantic 校验入参，`/health` 里真探一次 Redis（`{"ok":true,"redis":true}`）
- `Dockerfile`：`python:3.13-slim`，先拷 `requirements.txt` 再拷代码（改代码不重装依赖，重建 5 分半 → 0.3 秒）；`CMD uvicorn --host 0.0.0.0 --port 8000`
- `.dockerignore`：`.venv` / `__pycache__` / `.git` / `.env` / 运行时数据全部排除
- Redis：`history:{session_id}` 存对话历史，`HISTORY_TTL = 7 天`
- 三个数据卷：`travel-redis-data`（Redis 持久化）、`travel-profiles`（按人分的档案文件）

```bash
docker network create travel-net

docker run -d --name redis-travel --network travel-net -p 6379:6379 \
  -v travel-redis-data:/data redis:7-alpine redis-server --appendonly yes

docker build -t deep-travel-ai:1.1 .

docker run -d --name deep-travel --network travel-net -p 8001:8000 \
  -v travel-profiles:/app/data/profiles \
  -e REDIS_URL=redis://redis-travel:6379/0 --env-file .env deep-travel-ai:1.1
```

打开 `http://127.0.0.1:8001/docs` 就能直接调接口。

**三个发现（面试可讲）**

1. **「记得」不等于「写进档案」**。重启容器后 u1 还能答出「老王、两个人、南昌、两天」，我先以为档案生效了；一 `ls /app/data/profiles` 发现**目录根本不存在**——模型那次压根没调 `remember`，是 Redis 里的历史对话在扛。**排查记忆问题必须先分清哪一层在生效，别拿现象当结论。**
2. **串号的本体是全局变量，不是并发**。`SESSIONS = {}`、`data/profile.json`、`data/summary.txt` 三处都是"人人共用一份"，A 的话会被 B 读到。程序从不崩，但这是数据越权。改法是给每份状态都带上主人的 key：Redis key 加前缀、档案文件按 `session_id` 分文件、摘要同理。
3. **容器可写层不是存储**。档案写出来落在容器里，`docker rm` 就没了，`docker restart` 反而还在（只是进程重启）。挂上 `-v travel-profiles:/app/data/profiles` 之后才算真存住。**判据是"删掉容器还在不在"，不是"读得到读不到"。**

**这一版踩的三个坑**

1. **Docker Desktop 引擎起不来，报 `creating vhdx ... The filename, directory name, or volume label syntax is incorrect`**。清 `%LOCALAPPDATA%\Docker\wsl`、重置 `settings-store.json`、查 LxSS 注册表、重装发行版全无效，最后在报错弹窗点 `Reset to factory defaults` 一下就好了。**官方 Reset 比手工清配置快，而且它是唯一知道全部配置项在哪的人。**
2. **在云主机上装 Docker 成功了，跑容器失败**：`unshare: operation not permitted`。那台机器本身是个受限容器，没有 `CAP_SYS_ADMIN`，**能 `apt install` 不等于能 `docker run`**。
3. **Docker Hub 直连 21 秒超时**。在 `~/.docker/daemon.json` 配镜像加速器、`docker desktop restart` 之后，`python:3.13-slim` 11 秒拉完。**镜像拉不动先查网络出口，别怀疑 Docker 坏了。**

**设计取舍**：现在单机单容器，横向扩展还没做（多副本时 `SESSIONS` 这种进程内状态必须彻底清零）；档案仍是文件而非 Redis hash，好处是能直接 `cat` 看，坏处是没法做多副本共享。上线真跑之前，这两处得换。

## 上一版：v1.0 工程化

**v1.0 已完成**：让这个项目能被机器守、被别人用。11 个离线测试跑完只要 1.6 秒，每次 push 由 GitHub Actions 自动跑一遍。

- `tests/`：11 条离线测试，覆盖预算分项、档位校验、裁剪轮数、同义词打分、注入顺序、`to_text` 过滤
- `.github/workflows/ci.yml`：push 到 main 自动装依赖 + 跑测试，红了就是你的锅
- `context.py`、`scoring.py`：把 `trim` 和 `score_rules` 从"会连外部"的模块里拆出来的两个纯函数文件
- `scripts/`：v0.7 / v0.8 的两个验收脚本挪进来，跟单元测试分开
- `requirements.txt` 补上 streamlit，`ui.py` 支持从 Streamlit Cloud 的 Secrets 读密钥

**三个发现（面试可讲）**

1. **测试慢 8 分钟，根因不是测试，是 import 链**。`import evaluate` → `agent` → `rag` → `chromadb`，一个纯函数被拖进向量库的加载里。把 `trim` / `score_rules` 拆成不依赖任何外部的模块后，同样的测试 1.6 秒跑完。**能测的前提是能被单独 import。**
2. **模块级的 `get_client()` 会让 import 变成"必须要有密钥"**。CI 环境没有 `.env`，一 import 就 `RuntimeError`，测试根本跑不到第一行。改成用的时候再建客户端（懒加载），导入就安全了。
3. **`pytest` 会把根目录所有 `test_*.py` 当测试文件**。`test_summary.py` 是个手工验收脚本，模块顶层直接跑 8 轮对话——被收集以后每次跑测试都真金白银打模型，还跑 8 分钟。解决办法是 `pytest.ini` 里写 `testpaths = tests`，再把它挪进 `scripts/`。

**设计取舍**：CI 只跑离线测试，不跑评测。评测要密钥、要花钱、还慢（7 道题十几分钟），不适合每次 push 都跑；它是**改完 prompt 或工具后手工做的一步**。什么时候该进 CI：跑得起、结果稳定、失败了一定是代码错。三条缺一条就别放进 CI。

## 上一版：v0.9 评测

**v0.9 已完成**：给项目装一把尺子。固定题库 + 规则粗筛 + LLM 裁判，把「我觉得变好了」换成「分数从 3.83 到 4.5」。

- `data/evals.json`：7 道固定题（路线 / 单工具 / 预算 / RAG / 反幻觉 / 多轮 / 长对话记忆），每题带 `must_have` 关键词和 `criteria` 评分标准
- `evaluate.py` 四件事：`run_one()` 每题干净历史（有 `setup` 就先铺几轮）、`score_rules()` 关键词粗筛、`judge()` LLM 裁判打 0~5、`run_all()+main()` 出表并存 `data/eval_report.json`
- `agent.py` 两个开关：`KEEP_ROUNDS`、`USE_SUMMARY`，用环境变量控制，**做对比实验不用改代码**
- 基线（6 题）：规则均分 1.0、裁判均分 3.83、总消耗 17744 token

**三个发现（面试可讲）**

1. **规则分 1.0，裁判 0 分**。预算题的答案里出现了「住宿」两个字（「住宿建议选电梯低楼层」），规则判满分，但一分钱都没给。规则只看词在不在，不看词出现在哪、干什么用。
2. **0 分不是模型的错，是工具的错**。`estimate_budget` 只返回总价，模型抄不出分项。改工具（加分项拆分）→ 0 分变 3 分；再加 ±10% 区间 → 3 分变 5 分。**整个过程 prompt 一行没改。** 评测的真正价值是找出系统里最薄的那块板。
3. **摘要的消融实验**：同一道 8 轮记忆题，开着摘要是 3 分 / 29372 token，关掉是 2 分 / 52987 token。摘要**既提质量又降成本**（token 少 45%），而且关掉摘要后模型会把「原计划逛街」自信地说成「原计划熊猫基地」——记错比忘掉更危险。

**这一版踩的三个坑**

1. **用字符串替换改代码，把 `evaluate.py` 写成了两份**（两个 `load_evals`、两个 `run_one`）。Python 不报错，后定义的悄悄覆盖前面的，只有 `grep "^def "` 才看得出来。改完必须看结构，不只看有没有报错。
2. **环境变量在 `import` 时只读一次**，同一个进程里改 `os.environ` 不生效。做对比实验必须每个配置起一个独立进程。
3. **裁判也会错**。它和被测模型是同一个模型，天然偏袒。所以规则分和裁判分要并排看：两个都低才是真差，一高一低说明「提到了但没答到点上」。

**设计取舍**：裁判现在用同一个模型，属于「自己给自己打分」。下一步换成便宜模型当裁判 + 人工抽检 20 条做校准，否则分数只能横向比、不能当绝对质量。

## 上一版：v0.8 摘要记忆

**v0.8 已完成**：滑出窗口的对话不再直接扔掉，而是用模型滚动压成一段不超过 120 字的摘要，落盘 `data/summary.txt`，每轮拼回 system。

现在有三层记忆，各管各的：

| 层 | 存什么 | 存在哪 | 活多久 |
|---|---|---|---|
| 档案 | 你是谁：姓名、几个人、想去哪、几天 | `data/profile.json` | 永久，模型主动写 |
| 摘要 | 我们聊过什么：结论、偏好、禁忌、未决问题 | `data/summary.txt` | 随对话滚动重写 |
| 窗口 | 最近三轮的原话 | `messages` | 只在内存，滑出就没了 |

- `summarizer.py` 四个函数：`to_text()` 把消息列表转成人话（过滤 `tool` 角色和 `content=None`）、`summarize(dropped, old)` 把「旧摘要 + 本次被删对话」合并（`temperature=0.2`）、`load_summary()` / `save_summary()`
- `trim()` 改了签名：原来只删，现在**删之前先把被删的那段返回**——`dropped = messages[1:start]` → `del messages[1:start]` → `return dropped`
- `run()` 里 `if dropped:` 才摘要，没东西滑出就不花这次钱
- `build_system(base_prompt, profile, summary="")` 分两段拼：档案在前、摘要居中、优先级声明在最后

**实测八轮（一家三口带老人去成都四天，第 1 轮埋「带老人 / 走不了远路 / 不吃辣」）**

- 历史条数：5 → 13 → 15（触顶）→ 15 → 9（摘要生效，回落）→ 11 → 12 → 14，稳定在 9~15 条，不再无限涨
- 摘要长度：0 → 80 → 119 → 稳定 119~120 字，卡在 120 字上限
- 第 8 轮结束的 `summary.txt`：`成都4天3人带老人，忌辣不能走远，预算未定。宿定天府广场电梯房近地铁…D1武侯祠票50、60+凭证免票…`
- 第 9 轮问「我这趟有什么限制？」→ 直接答出忌辣、老人走不远、一天两个点、避开春熙路，四项全中。**这四条第 1 轮就说了，早就滑出窗口**

**这一版踩的四个坑（面试可讲）**

1. **`trim` 改成返回被删段，`return` 忘了写**。签名还写着 `-> None`，`run()` 里 `dropped = trim(...)` 永远是 `None`，`if dropped:` 永远假——摘要一次都没生成过，不报错、不崩，只是这个能力等于不存在。**静默失效比报错难查十倍，改完必须打印中间变量确认。**
2. **列表推导里少写变量名**：`if ["role"]=="user"` 是拿列表 `["role"]` 跟字符串比，永远不成立，`user_index` 恒空，`trim` 直接 `return []`。这种错 IDE 不报红，只能靠跑。
3. **`del` 的先后顺序**：`dropped = messages[1:start]` 是切片拷贝，`del messages[1:start]` 才动原列表。顺序写反，就是「拷到的被删了、原列表没动」。
4. **PyCharm 自动补全的垃圾 import**：`from turtledemo.penrose import start`、`from openai import models`。前者在 `agent.py`、`guide.py` 里已经踩过两次，属于敲 `from` 时弹出候选直接回车。

**设计取舍**：摘要是有损压缩，压错了没法回滚；而且每滑出一轮就多调一次模型，等于每轮多花一次请求。下一步该做**评测**——用 LLM 打分量化「答得好不好」，才知道 120 字是不是最优。

## 上一版：v0.7 remember 工具

**v0.7 已完成**：模型自己判断该记什么，调用 `remember` 写进档案，不再靠手工填 `profile.json`。

- 工具从 4 个变 5 个：`get_spot_detail` / `list_spots` / `estimate_budget` / `search_spots` / `remember`
- `remember(key, value)` 在 `user_profile.py`：白名单校验（复用 `LABELS` 的键）→ 类型归一化 → `load` → 改 → `save`
- 写入类工具必须服务端再校验一遍：`key` 用 `enum` 钉死，函数里还要查白名单，**不信任模型给的参数**
- 验收方式：清空档案 → 说「我叫老王，两个人，准备去重庆，玩三天」→ **换一个全新的 history** 再问，四项全对

**这一版挖出的三个坑（面试可讲）**

1. **`TOOLS` 和 `TOOL_MAP` 是两张表，漏一张就是静默失效**。`search_spots` 从 v0.4 起只注册进了 `TOOL_MAP`、忘了写进 `TOOLS`，模型根本不知道有这个工具，所以一次都没调用过——不报错、不崩，只是这个能力等于不存在。`TOOL_MAP` 决定「能不能执行」，`TOOLS` 决定「模型知不知道」。
2. **写入工具必须做数据归一化**。模型第一次给的是 `cities: "重庆"`（字符串）和 `days: "三日"`（中文数字），和 v0.6 手写的 `["成都"]`、`5` 类型不一致，下游一算预算就炸。解法不是骂模型，是在 `remember` 里统一：`cities` 拆成列表，数字字段 `int()` 转，转不了就原样存**不抛异常**（工具里抛异常整轮对话就断了）。
3. **相对路径依赖启动目录**。`PROFILE_PATH = "data/profile.json"` 在项目根跑没问题，换个工作目录 `load()` 就静默返回 `{}`，看起来像"记忆坏了"。改成 `Path(__file__).parent / "data" / "profile.json"`。

**设计取舍**：现在模型既能读也能写档案，下一步该补的是**可回滚**——记住之后用户说"记错了"，目前只能手工改文件。

## 上一版：v0.6 长期记忆

**v0.6 已完成**：稳定事实（姓名、人数、城市）单独存 `data/profile.json`，每轮拼进 system，不再随滑动窗口丢失。

- `user_profile.py` 三个函数：`load()` 读不到或 JSON 坏了都返回 `{}`、`save()` 保中文、`build_system()` 拼档案
- `run()` 里只加一行：`messages[0]["content"] = build_system(SYSTEM_PROMPT, load())`，放在 `trim` 之后
- 实测五轮：第 5 轮问「我叫什么」，能直接答出「自己猜」，而 v0.5 时它反问「你还没告诉过我」

**这一版踩的两个坑（面试可讲）**

1. **`json.load` 和 `json.loads` 是两回事**。`load(f)` 读文件对象，`loads(s)` 读字符串。写成 `json.loads(f)` 直接 `TypeError`。同理 `json.dump(obj, f)` 对 `json.dumps(obj)`。
2. **档案放 system 末尾，模型不认**。第一版把「已知信息：姓名：「自己猜」」拼在人设最后，模型五轮后照样说“你没告诉过我”。原因：对话历史里从没出现过这个名字，模型把末尾这行当成系统自行猜测。改成放在 system **最前面**，并写明「此前亲口提供、由程序记录、优先级高于对话历史、不要反问」，立刻生效。**persistent 事实的位置和措辞，比事实本身更影响召回。**

**设计取舍**：profile 目前是手工填的，还没让模型自己决定该记什么。下一步给个 `remember(key, value)` 工具，让它自己落盘。

## 历史版本：v0.5 Streamlit 界面

**v0.5 已完成**：把 `agent.run()` 包成网页聊天窗，浏览器里直接能用。

- 入口 `ui.py`，只 import 三样：`streamlit`、`persona.SYSTEM_PROMPT`、`agent.run` —— 完全不碰 `guide.py`
- 历史放 `st.session_state.history`，用 `if "history" not in st.session_state` 只建一次
- 渲染时跳过两类条目：`role="tool"`（不是合法聊天角色）、`content` 为 `None` 的 assistant（带 `tool_calls` 的决策记录，没有文字）
- 调 `run()` 之前**不要**手动 append 用户消息，`run()` 内部第 93 行已经 append，否则一轮会被记成两轮
- 侧边栏挂历史条数 + 清空按钮（清空后 `st.rerun()`）
- 实测：网页里 1 → 5 → 9，第四轮 13、第五轮回落 11，`trim` 在 UI 下同样生效

**这一版踩的两个坑**

1. `st.title=("深度游 AI")` 是**赋值**不是调用，页面什么都不显示 —— 少了调用括号，`st.title` 这个函数被覆盖成字符串。
2. Streamlit 每次交互都把脚本从头重跑一遍，普通变量每轮清零。历史不放 `st.session_state`，就变成「每说一句都失忆」。

## 早期：v0.4 function calling

**v0.4 已完成**：模型自己决定「查景点 / 列景点 / 算预算 / 查资料」，代码只负责执行和回填。

- 工具层 `tools.py`：三个纯函数，不碰 self、不 print、不调外部服务
  - `get_spot_detail(name)` → 按名字返回景点 dict，查不到返回 `None`
  - `list_spots(city, type)` → 两个可选条件筛选，返回景点名列表
  - `estimate_budget(days, people, level)` → 总价 = 天数 × 人数 × 每日人均（穷游 180 / 常规 380 / 舒适 800）
- 编排层 `agent.py`：`TOOLS` 描述（字符串）→ `TOOL_MAP`（函数对象）→ `run()` 循环
- 第四个工具 `search_spots` 把 v0.3 的 RAG 挂成工具，阈值兜底仍在工具内部
  - 它不放 `tools.py`：这个函数要调 embedding 接口，属于外部服务；`tools.py` 只放本地确定性计算
- 裁剪搬进 `run()`：按「轮」切，`len(user_index)` 守卫，`del messages[1:start]` 原地生效
- 实测五轮：历史条数 3 → 7 → 11 → 13 → 11，触顶后回落，不再无限增长

**踩过的三个坑（面试可讲）**

1. `TOOL_MAP` 引用 `search_spots` 时函数还没定义 → `NameError`。模块级字典必须在所有函数定义之后。
2. `messages.append(msg)` 存的是 SDK 的 `ChatCompletionMessage` 对象，`trim` 里按 `m["role"]` 当字典用 → `not subscriptable`。改成 `msg.model_dump()` 存纯 dict。
3. 裁剪守卫从「条数」改「轮数」。v0.2 一轮 2 条、v0.4 一轮最多 4 条（user + assistant(tool_calls) + tool + assistant），`len(messages) <= 1 + K*2` 这套判断在工具调用后直接失效，会 IndexError。

**已知取舍**：RAG 从「前置固定步骤」变成「工具」之后，「只能依据资料」的硬约束变软了 —— 实测它会把资料里没有的细节（某家面馆、某点前有旅行团）顺手补进去。主流做法是双保险：工具内部保留距离兜底，返回文本里再附一句「以下资料未提到的内容不要补充」。

**下一步（v0.6）**：长期记忆。名字、人数、城市这类稳定事实单独存 `profile.json`，每轮拼到 system 前面，不再随滑动窗口消失。

## 历史版本

**v0.3.1 已完成**：幻觉控制两道闸。
- 代码闸：`MAX_DISTANCE = 1.25`（实测标定：相关组最大 1.2030，无关组最小 1.3083），超过直接回兜底话术，不发给模型
- prompt 闸：「只能依据资料，不得用自身知识补充事实」
- 补数据后重建：`spots.json` 由 18 条增至 21 条（新增南昌拌粉、瓦罐汤、绳金塔美食街），删 `data/chroma` 重跑 `rag.py`，南昌美食不再误命中八一馆

**v0.3 已完成**：21 条景点数据 → 向量检索 → 拼进对话。
- 嵌入用智谱 `embedding-3`（2048 维），不用 Chroma 默认的英文模型 MiniLM
- 库存在 `data/chroma`，`build()` 有 `count() > 0` 守卫，不重复入库
- 检索结果只在当轮请求里拼装，不写进历史，历史保持干净

**v0.2 已完成**：滑动窗口裁剪，只保留最近 3 轮对话，`system` 恒定在首位。
- 按「轮」切不按「条」切：先定位所有 `user` 消息，取倒数第 3 个作起点，保证提问与回答成对
- 稳态：`/history` 稳定在 7~8 条，不再增长
- 已复现的代价：聊到第 5 轮时，最早那句「我叫什么」被挤出窗口，模型会反问「你还没告诉过我」

**v0.1 已完成**：大模型调用 + 人设约束 + 流式输出 + 多轮上下文 + token 统计。
实测：输入「成都，两个人，两天，想吃辣」，模型先给安排再反问能不能吃麻，单次约 1350 tokens。

## 目录结构

```
deep-travel-ai/
├── ui.py            v0.5 网页入口：session_state 存历史，只调 run()
├── user_profile.py  v0.6~v0.7 长期记忆：load / save / build_system / remember
├── test_remember.py v0.7 验收脚本：清空档案 → 说一句 → 换新会话追问
├── agent.py         v0.4 唯一入口：TOOLS / TOOL_MAP / trim / run，底部五轮自测
├── tools.py         工具层：三个纯函数 + 模块级 SPOTS
├── rag.py           检索层：建向量库、查询 top-k、MAX_DISTANCE 阈值
├── calibrate.py     阈值标定脚本：算相关组与无关组的距离分布
├── guide.py         v0.1~v0.3 的对话核心（流式 + RAG + 裁剪），已归档
├── main.py          v0.3 的命令行入口，只管输入输出
├── persona.py       导游人设 prompt（产品的差异在这里）
├── config.py        读 .env、创建模型客户端
├── data/
│   ├── spots.json   21 条景点/美食数据（自己录的）
│   ├── profile.json 长期档案（姓名/人数/城市），含个人信息，不进 git
│   └── chroma/      向量库（自动生成，可删）
├── 面试题库.md       边做边攒的问答
├── requirements.txt
├── .env             密钥（不进 git，已在 .gitignore）
└── .env.example     模板，给仓库看的
```

分层原则：`agent`（编排）→ `tools`（本地计算）→ `rag`（检索）→ `config`（外部依赖）。
`tools.py` 不许 import 任何网络客户端，`agent.py` 负责所有外部调用 —— 这条线划清，加第五个工具时就不会乱。

## 运行方式

终端（PowerShell）：

```powershell
cd C:\Users\31054\Doubao\chats\2026-12-07\new-chat\deep-travel-ai
.\.venv\Scripts\python.exe agent.py     # v0.4 五轮自测
.\.venv\Scripts\python.exe test_remember.py   # v0.7 记忆验收（会清空 profile.json）
.\.venv\Scripts\python.exe main.py      # v0.3 流式对话（/reset、/usage、exit）
.\.venv\Scripts\python.exe -m streamlit run ui.py   # v0.5 网页界面，开 http://localhost:8501
```

PyCharm 注意：本机 `.venv` 是 Python 3.13 建的，PyCharm 2022.2.1 选不到 3.13 解释器。
现有解法是 PyCharm Community 2025.2.6.1 已绑定 `.venv\Scripts\python.exe`。

## v0.4 要真正看懂的三个点

1. **两副面孔**：模型这一轮要么给 `content`，要么给 `tool_calls`。
   `tool_calls[].function.arguments` 是 **JSON 字符串**，必须 `json.loads`；空串要给 `{}` 兜底。

2. **回填是三条消息，顺序不能错**：
   assistant（带 tool_calls，原样放回）→ 每个调用一条 `role="tool"` + 对应 `tool_call_id` → 再请求一次。
   少了第一步或 id 对不上，接口直接 400。

3. **`**args` 是解包**：`TOOL_MAP[name](**args)` 等价于 `get_spot_detail(name="武侯祠")`。
   dict 的键必须和函数形参名一字不差，否则 `TypeError`。

## 已知局限（下次面试可主动说）

- 记忆是单向的：模型能记也能改，但用户说"记错了"时没有回滚/删除工具，只能手工改文件。
- 裁剪只解决「最近在聊什么」，不解决「这个人是谁」；摘要压缩是另一条路。
- 工具越多，模型选错的概率越高；description 写得含糊，它就会调错工具或填错参数。
- RAG 变成工具后，prompt 层的硬约束变软，还有幻觉空间。

## 路线图

| 版本 | 加什么 | 学到的工程概念 |
|---|---|---|
| v0.1 | 聊天导游 | SDK 调用、流式、messages 结构、密钥管理 |
| v0.2 | 对话记忆 | 滑动窗口 / 摘要压缩、token 预算 |
| v0.3 | RAG 景点库 | 文档切分、Embedding、Chroma 检索、距离阈值 |
| v0.4 | function calling 四工具 | 工具定义、参数校验、工具调用循环、编排分层 |
| v0.5 | Streamlit 演示 | session_state、脚本重跑模型、前后端串起来 | ✅ 已完成 |
| v0.6 | 长期记忆 profile | 短期窗口 vs 持久事实、profile 注入位置 | ✅ 已完成 |
| v0.7 | remember 写入工具 | 只读工具 vs 写入工具、服务端二次校验、数据归一化 | ✅ 已完成 |
| v0.8 | 摘要记忆 | 滚动摘要、捕获被删段、摘要 vs 档案的分工 | ✅ 已完成 |
| v0.9 | 评测体系 | 固定题库、规则粗筛、LLM 裁判、消融实验 | ✅ 已完成 |
| v1.0 | 工程化 | 离线测试、GitHub Actions、纯函数拆分、云端部署 | ✅ 已完成 |

