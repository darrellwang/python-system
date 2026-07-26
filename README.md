# python-system

生产级 Python 微服务系统模板：**FastAPI + 六角架构（Ports & Adapters）+ Transactional Outbox / NATS JetStream + PostgreSQL + JWT**，uv workspace 单仓库多包管理。

> 本项目是 `golang-system` 的 Python 同构实现：相同的业务（Item/Order 双服务）、相同的 REST API、相同的事件契约与数据表结构、相同的 Istio 治理配置，可直接对比两种语言的工程化实践。

## 模块

| 模块 | 说明 |
|------|------|
| `python-app` | 商品服务（Item Service，:8080），REST `/rest/v1/items` |
| `python-app2` | 订单服务（Order Service，:8081），REST `/rest/v1/orders` |
| `python-commons` | 共享库：日志、中间件、JWT、Outbox、JetStream、OTel、Metrics、asyncpg、httpx、错误模型 |
| `python-events` | 事件契约：NATS subject 常量、泛型 Event 信封、Payload 模型 |
| `python-system-chart` | Helm Chart（2 服务 + 2 PostgreSQL + NATS + HPA） |
| `istio-config` | Istio 治理：熔断、限流、API 网关、路由 |

## 快速开始

```bash
make install        # uv sync --all-packages（安装全部依赖到根 .venv）
docker compose up -d
make migrate        # Alembic 数据库迁移（两个库）
make run-app        # 终端 1：商品服务 :8080
make run-app2       # 终端 2：订单服务 :8081
```

验证：

```bash
curl http://localhost:8080/admin/health/readiness
curl http://localhost:8081/admin/health/readiness
```

完整文档：**[SETUP_AND_DEPLOY_GUIDE.md](./SETUP_AND_DEPLOY_GUIDE.md)**（从零搭建 + 端到端验证 + Docker/Helm/Istio 部署全流程）、[ARCHITECTURE.md](./ARCHITECTURE.md)（架构详解）。

## 常用命令

```bash
make help           # 全部命令
make test           # 单元测试（pytest，内存 fake，无需 DB/NATS）
make lint           # Ruff 检查
make docker-build   # 构建服务镜像
make istio-all      # K8s + Istio 一键部署
```

## 技术栈

Python 3.12 · FastAPI · Uvicorn · Pydantic v2 · asyncpg · Alembic · nats-py (JetStream) · Outbox · PyJWT · OpenTelemetry · structlog · prometheus-client · pytest · Ruff · uv · GitHub Actions
