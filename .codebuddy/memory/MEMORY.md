# python-system 项目长期记忆

## 项目定位
`python-system` 是 `~/workspace/golang-system` 的 Python 同构实现（FastAPI + 六角架构 + 事件驱动），业务/接口/事件契约/表结构/Istio 治理与 Go 版一一对应。参考文档：`~/workspace/prog-lang/enterprise-architecture-guide.md`、`~/workspace/java-cloud`。

## 核心约定
- 依赖管理只用 **uv workspace**（根 `pyproject.toml` 声明 4 成员包，单 `.venv`）；新增依赖用 `uv add --package <pkg>`，改完跑 `make install` 更新 uv.lock
- 配置全部走环境变量（pydantic-settings，无 .env）；DB_* 默认值与 docker-compose 一致，本地零变量启动；PROD 模式会打印不安全默认值警告
- 统一响应信封 `{"success", "data"|"error"}`；错误用 `python_commons.apperror.AppError(status_code, message)` 贯穿各层
- 事件发布用 `_publish_async`（asyncio.create_task），失败只记日志
- Lint/格式化用 Ruff（E,F,I,UP,B,SIM，line-length 120）；测试用 pytest asyncio auto 模式，服务层用内存 fake
- 指标名与 Go 版保持一致：http_requests_total / request_duration_seconds / active_requests / errors_total

## 本机环境注意事项
- **docker compose 插件损坏**：`~/.docker/cli-plugins/docker-compose` 是 0 字节空文件，`docker compose` 不可用。需要编排时用 `docker run` 起容器，或修复该插件
- **本机有代理环境变量**（含 SOCKS）：httpx 客户端必须 `trust_env=False`（commons 的 ServiceClient 已处理）；curl 访问 localhost 注意 proxy 干扰
- Python 3.12.3 + uv 0.10.12 已装；kubectl/helm/istioctl 未确认安装
- 2026-07-26 验证时曾用 docker run 起了 python-app-db(5432)/python-app2-db(5433)/python-nats(4222) 三个容器，并后台运行了两个服务

## Python 工程化经验
- 类内方法名遮蔽内置类型（list/dict 等）会破坏后续方法注解 → 文件头加 `from __future__ import annotations`
- Alembic async 模式：`alembic/env.py` 从 DB_* env 构建 `postgresql+asyncpg://` URL，alembic.ini 用 `script_location = %(here)s/alembic` 做到 cwd 无关
- Pydantic v2 泛型信封用 3.12 新语法 `class Event[T](BaseModel)`（ruff UP046）
