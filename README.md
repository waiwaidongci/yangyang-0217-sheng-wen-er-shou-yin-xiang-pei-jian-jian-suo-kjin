# 声纹 · 二手音响配件检索

二手音响旋钮和面板的几何测量进入在线服务，交付可供装配复核的实测配件短名单。

回声二手音响维修柜台每天整理不同生产批次的旋钮。柜员从机拆来源、修理师兼容笔记和实际量测三路找候选，卡尺漏测时转人工。台架试装同时保存图纸、实物与量测修订，旧件售出或新版图纸覆盖序列段时重新检查。

## 快速启动

```sh
python3 -m app demo
python3 -m app seed
python3 -m app commands --role admin
python3 -m app api
```

`demo` 在临时库执行整条主流程与退化分支，输出 JSON；`seed` 幂等写入日常样例。
`call` 接受具体命令名、`--body` JSON 与 `--role`。完整示例在 [操作剧本](docs/workflow.md)。
本地默认使用 `data/service.sqlite3`。HTTP 入口为 `http://127.0.0.1:8000`，生产部署须设置独立账号口令和签名密钥。

```sh
docker compose up --build --wait
docker compose exec api python3 -m app demo
python3 -m unittest -q
```

Compose 将 HTTP 网关绑定本机端口 19736。五个服务分别处理 API、代理、业务后台周期、SQLite WAL 检查点与审计健康。
本地开发口令为 `admin-demo`、`operator-demo`、`viewer-demo`，对应签发人、操作员和只读访问。API 优先使用 `/session` 获取令牌。
项目使用 Python 3.11.2 标准库和 SQLite，空的依赖清单无需安装。已具备 pytest 的开发环境可另运行 `pytest -q`。

## 目录结构

```text
app.py                       CLI、播种、演示及 API 入口
runtime/                     HTTP、鉴权、分发、SQLite 事务、独立后台职责
domain/                      业务命令、领域规则及关系型存储定义
  bench.py    机型装配基准
  inventory.py    实物台账及交易封存
  measurements.py    量测复核与样本隔离
  candidates.py    配件兼容线索与多路归并
  bench_trials.py    装配试验记录与三版复验
  migrations/                按业务职责演进的领域表、外键和索引
fixtures/                    本地样例及结构化演示动作
tests/                       各业务模块的隔离数据库回归测试
docs/                        工作剧本、运行、接口、恢复和角色说明
Dockerfile                   锁定 Python 补丁版的标准库镜像
docker-compose.yml          API、网关、后台周期、存储与审计
```

本项目采用 [MIT 许可](LICENSE)。
