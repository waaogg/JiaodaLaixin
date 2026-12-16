# 交大来信 · 公开版

[打开交大来信](https://campus.waaogg.cn/)　[反馈公开内容错误](https://github.com/waaogg/JiaodaLaixin/issues)

直接查校园公开通知，点进正文核对来源。可选的学生档案、收藏、追踪、清单、已读和站内消息保存在当前浏览器的 IndexedDB 中。问题只用于页面内检索，不写入分享链接。换设备、换浏览器或从微信切换到系统浏览器，数据可能不互通。清除网站数据会丢失记录，共用设备建议选“仅本次使用”。

## 独立运行

推荐 Python 3.12。运行目录包含本仓库的源文件。准备一个新的环境和空的数据目录，不导入比赛演示库。先在一个终端启动采集，另一个终端使用同一环境启动 Web。

~~~sh
python -m pip install -r requirements-public.txt
python public_worker.py --init-only
python public_worker.py
~~~

~~~sh
python server.py --port 18789
~~~

打开 [本地公开版](http://127.0.0.1:18789/)。首次启动时列表为空，采集进程会独立检查公开栏目。只需单次检查时运行 `python public_worker.py --once`。在服务器上，用服务管理器分别托管两个进程，保持一个采集写入进程，Web 仅监听回环地址。由已有 HTTPS 反向代理设置正确的 Host。公开版使用 Waitress，不加载演示环境的密钥、示例档案、固定日期和模型缓存。

| 配置 | 用途 |
| --- | --- |
| `CAMPUS_PUBLIC_DATA` | 两个进程共同使用的独立公共目录，默认 `.public-data`。不得通过静态文件服务暴露该目录 |
| `CAMPUS_PUBLIC_HOST` | 代理传入的正式站点域名。本机缺省为 `127.0.0.1:端口` |
| `CAMPUS_PORT` | Web 回环端口，默认 18789，也可通过 `--port` 指定 |

## 数据边界

- `public_worker.py` 根据公开来源清单分批检查列表和正文，按主机节流并尊重访问限制。`public_facts.py` 筛选公开字段和证据，名单类通知仅提供公开入口。未核实的附件、海报和不完整日期需要回到原文确认。
- `public_db.py` 在单一事务中维护公共资料和变更，使用回滚日志。`server.py` 提供固定静态资源及只读接口。访问公开网址时，代理和站点可能保留常规访问记录。
- `desk/public-sync.js` 校验批次与分页。`desk/local-store.js` 在本地事务提交后才确认写入。`desk/local-feed.js` 生成日报、变化与截止提醒，`desk/local-search.js` 用本地公开索引核对问题。页面可见时约每分钟检查公共变化，关页期间没有主动推送。导出的日历是一次性副本。
- `demo.py --rehearse` 保留本地演示。公开入口不运行演示分发器，也不调用生成模型。信息由学生团队整理，重要安排请以校方原文为准。反馈时仅提供公开通知链接与有误字段。

| 只读路径 | 作用 |
| --- | --- |
| `/healthz` | 服务状态、版本与运行模式 |
| `/api/public/feed` | 首屏摘要、来源状态及快照边界。后续页携带公开的 `epoch`、`through`、`page` |
| `/api/public/changes` | 指定 `epoch` 和 `after`，返回当前变动。批次变化、游标过期或更新过多时要求重建公开索引 |
| `/api/public/notices/{id}` | 单条公开摘录、证据和近 30 天内最多 15 次修订记录 |
| `/n/{id}` | 单条公开分享地址 |

## 运维与恢复

采集进程每小时在数据目录的 `backups` 生成一致性副本，做 SQLite 完整性检查，保留最近 8 份。另存一份到受控的独立存储。监测服务状态、采集心跳、来源延迟、备份时间、磁盘空间与 5xx。公共库无法恢复浏览器里已清除的个人记录。

1. 用 `python server.py --export-static fallback.html` 预先生成只含公开链接的应急页。需要临时降级时，保留同一域名配置，以 `python server.py --static fallback.html` 启动并检查 `/healthz` 的运行模式。
2. 恢复时，将 `CAMPUS_PUBLIC_DATA` 指向全新目录。运行 `python public_worker.py --restore 路径/备份.sqlite`，校验完整性并更换公共批次号。保留原目录，旧批次客户端会重新获取公开索引。
3. 使用独立回环端口检查首页、变动和详情。切换前停止旧采集进程，切换后确认只有一个写入进程。应急页无个人功能，不会改动本机档案。

## 验证

下面的测试默认只启动本机服务。用例均为虚构材料，不能并入公开库。浏览器回归可使用现有 Chrome，WebKit 需通过 Playwright 安装。测试依赖与运行依赖分离。

~~~sh
python -m pip install playwright aiohttp psutil
node tests_public/acceptance.mjs
python -m tests_public.smoke
python -m tests_public.capacity --tier 100 --output qa-output/tier100.json
python -m tests_public.capacity --tier 500 --output qa-output/tier500.json
~~~

建议使用 Node.js 22.12 或更新版本。`PYTHON` 可指定 Python 可执行文件。容量测试只访问脚本自行创建的回环端口，分别生成 1,000 与 5,000 条虚构通知。添加 `--brief` 可缩短为冒烟检查。实际访问速度还取决于校园网络和终端。
