# python-system 整体技术架构

> 微服务架构 + RKE2 + Istio Service Mesh 治理层
>
> 与 `golang-system` 同构的 Python (FastAPI) 实现

## 整体架构图

```
                         ┌──────────────────────────────────────────────┐
                         │              客户端 / 前端应用                 │
                         └──────────────────┬───────────────────────────┘
                                            │ HTTPS (TLS 终止, cert-manager 签发)
                                            ▼
┌────────────────────────── RKE2 Kubernetes 集群 ──────────────────────────────────┐
│                                                                                  │
│  ┌────────────────────────── istio-system ──────────────────────────┐            │
│  │  istiod (控制平面: 服务发现/配置下发/证书签发)                      │            │
│  │  istio-ingressgateway (南北向入口, HPA 1~5)    ◄── LoadBalancer  │            │
│  │  Kiali │ Prometheus │ Grafana │ Jaeger  (可观测性套件)            │            │
│  └──────────────────────────────────────────────────────────────────┘            │
│                                                                                  │
│  ┌────────────────────────── default 命名空间 (istio-injection=enabled) ────────┐│
│  │                                                                              ││
│  │   ┌───────────────────────┐          ┌───────────────────────┐               ││
│  │   │ python-app (Item 服务) │          │ python-app2 (Order服务)│              ││
│  │   │ ┌─────┐  ┌──────────┐ │  HTTP    │ ┌─────┐  ┌──────────┐ │               ││
│  │   │ │envoy│─►│ uvicorn  │ │◄─────────┼─│envoy│─►│ uvicorn  │ │               ││
│  │   │ │proxy│  │ :8080    │ │ item_client│proxy│  │ :8081    │ │               ││
│  │   │ └─────┘  └────┬─────┘ │  同步调用  │ └─────┘  └────┬─────┘ │               ││
│  │   │  限流/熔断/mTLS │       │          │  限流/熔断/mTLS  │       │               ││
│  │   └───────────────┼───────┘          └───────────────┼───────┘               ││
│  │                   │                                  │                       ││
│  │              ┌────▼─────┐                       ┌────▼─────┐                 ││
│  │              │postgres- │                       │postgres- │                 ││
│  │              │app :5432 │                       │app2 :5432│                 ││
│  │              │ (app_db) │                       │(app2_db) │                 ││
│  │              └──────────┘                       └──────────┘                 ││
│  │                   │                                  │                       ││
│  │                   └──────────►  ┌──────────┐  ◄──────┘                       ││
│  │              item.created/...   │   NATS   │  order.created/...              ││
│  │                    pub ────────►│JetStream │◄──────── sub                    ││
│  │                                 │  :4222   │                                 ││
│  │                                 └──────────┘                                 ││
│  └──────────────────────────────────────────────────────────────────────────────┘│
└──────────────────────────────────────────────────────────────────────────────────┘
```

## 分层说明

### 1. 基础设施层 — RKE2

- RKE2 作为 Kubernetes 发行版（默认 Canal CNI，所以 `istio-config.yaml` 中 `cni.enabled: false`，流量劫持走 sidecar initContainer iptables 方案）。
- 工作负载用 Helm Chart (`python-system-chart`) 统一部署，两个服务均配 HPA（2~10 副本，CPU 80%）。

### 2. 服务治理层 — Istio Service Mesh

治理核心，全部配置在 `istio-config/`：

| 治理能力 | 实现方式 | 对应配置 |
|---|---|---|
| 入口网关 | `Gateway` + `istio-ingressgateway` (LoadBalancer) | `gateway.yaml` |
| 路由/灰度 | `VirtualService`（路径前缀路由、subset v1/v2、超时 30s、重试 3 次、默认 404） | `virtual-service-gateway.yaml` |
| 熔断 | `DestinationRule` outlierDetection（连续 5 次 5xx/网关错误，熔断 30s，最大驱逐 50%） | `destination-rule-circuit-breaking.yaml` |
| 连接池 | TCP 100 连接 / HTTP2 100 并发 / 每连接 10 请求 | 同上 |
| 负载均衡 | `LEAST_CONN`（v1 subset 用 ROUND_ROBIN） | 同上 |
| 限流 | `EnvoyFilter` 本地令牌桶（app: 100 桶/10QPS 补充；app2: 50/5QPS，返回 429） | `envoy-filter-rate-limiting.yaml` |
| mTLS | 全局开启（`global.mtls.enabled: true`），sidecar 间自动双向 TLS | `istio-config.yaml` |
| TLS 证书 | cert-manager + Let's Encrypt（HTTP-01），Gateway 443 端口 SIMPLE 模式，80 强制跳 HTTPS | `gateway.yaml` |
| CORS | 网关层 VirtualService corsPolicy + 应用内 CORSMiddleware 双保险 | 同上 |

### 3. 业务服务层 — 六角架构微服务

两个服务同构，均为 `domain → service → adapters (repository / messaging)`，驱动侧为 `ports/http (FastAPI handler)`：

```
┌──────────────────────── python-app / python-app2 ───────────────────────┐
│  驱动侧 (driving)        应用核心 (hexagon)           被驱动侧 (driven)  │
│                                                                         │
│  ports/http/handler.py   domain/models.py            adapters/          │
│  (FastAPI APIRouter) ──► service/ports.py (Protocol) ◄── repository/    │
│                          service/*_service.py              postgres.py  │
│                          (业务逻辑, 无框架依赖)          messaging/     │
│                                                              nats.py    │
│                                                         client/ (app2)  │
└─────────────────────────────────────────────────────────────────────────┘
```

- **python-app** (Item 服务，:8080)：REST `/rest/v1/items`，发布 `item.created/updated/deleted` 事件，提供 `item.get_by_id` request-reply。
- **python-app2** (Order 服务，:8081)：REST `/rest/v1/orders`，通过 `item_client` (httpx) 同步查 Item，通过 NATS 订阅 `item.deleted/updated` 并发布订单事件。
- 服务内自带治理能力作为 Mesh 的补充：`/metrics` Prometheus 端点、CORS 中间链、TLS 启动支持、Alembic 数据库迁移。

关键实现细节：

- **Transactional Outbox + JetStream**：业务写库与 `outbox_events` 同事务；`OutboxRelay` 后台把未发布行投递到 JetStream 并 ACK 标记；消费者用 durable + manual ack + queue group。
- **订单自动取消**：app2 按 `order_items.item_id` 查库取消 pending 订单（无进程内存态，多副本安全）。
- **订单价格**：创建订单时从 Item 服务目录价取值，客户端不可改价。
- **JWT 鉴权**：`AUTH_ENABLED` 开启后 `/rest/*` 需 `Authorization: Bearer`；`/admin/*`、`/metrics` 保持探针可用。
- **统一响应信封**：成功 `{"success": true, "data": ...}` / 失败 `{"success": false, "error": ...}`；`AppError` 携带 HTTP 状态码贯穿各层，由 FastAPI 异常处理器统一转信封。
- **中间件链**（外→内）：CORS → RequestID → Auth → MaxBodySize（1 MiB）→ ContentType → Metrics → Logging。

### 4. 数据与消息层

- **每服务独立数据库**：PostgreSQL 16 × 2（`app_db` / `app2_db`），符合 Database-per-Service；asyncpg 连接池 + 原生 SQL（与 Go pgx 相同的查询语句）。
- **NATS JetStream** 做领域事件总线（stream `EVENTS`，subjects `item.>` / `order.>`）；`item.get_by_id` request-reply 仍走 Core NATS。
- **Outbox**：写路径先落库，再由 relay 发布，避免 fire-and-forget 丢事件。
- **Queue Group + durable consumer**：多实例部署时同组内负载均衡、可重放。

### 5. 共享代码层 (uv workspace)

- `python-events`：事件契约（subject + payload，Pydantic 模型）。
- `python-commons`：`logging`(structlog)、`httputil`(响应信封/异常处理器)、`middleware`、`metrics`、`database`、`httpclient`、`messaging`、`apperror`。
- 根 `pyproject.toml` 声明 workspace，成员间以本地路径 editable 依赖，单 `.venv` 管理，对应 Go 的 `go.work`。

### 6. 可观测性层

- **指标**：Sidecar 指标 + 应用 `/metrics`（`http_requests_total`、`request_duration_seconds`、`active_requests`、`errors_total`，与 Go 版同名）→ Prometheus → Grafana。
- **拓扑**：Kiali 实时服务依赖图。
- **追踪**：Jaeger（`PILOT_TRACE_SAMPLING: 1.0`，采样 1%，生产建议调高）。
- **日志**：应用 structlog（DEV console / PROD JSON 到 stdout）+ Envoy access log JSON，由 Fluent Bit 统一采集。

## 关键流量链路

### 南北向（外部进入）

```
Client → IngressGateway:443 (TLS 终止) → VirtualService 按路径路由
       → 目标 Pod sidecar (限流→熔断→mTLS) → uvicorn (FastAPI)
```

### 东西向

- **同步**：`app2 → item_client (httpx) → python-app:8080`，全程 sidecar mTLS + LEAST_CONN 负载均衡；`ServiceClient` 自动解响应信封并把 404/400/409 映射为 `AppError`。
- **异步**：`app 发布 item.* → NATS → app2 消费`，NATS 流量默认不走 sidecar HTTP 治理（TCP 级别仍有 mTLS）。

## 部署与运维

`deploy-istio.sh` 一条命令完成全流程：

```bash
./deploy-istio.sh install   # 完整安装 (Istio + 微服务 + 迁移 + 治理 + 可观测性)
./deploy-istio.sh verify    # 验证部署
./deploy-istio.sh test      # 运行测试 (fortio 压测熔断/限流)
./deploy-istio.sh cleanup   # 清理环境
```

分阶段执行：`istio` → `microservices` → `governance` → `observability`。

本地开发依赖（PostgreSQL × 2 + NATS）由 `docker-compose.yml` 提供。

## 与 golang-system 的差异说明

1. **修正双入口问题**：Chart 中 `ingress.enabled` 默认 `false`，生产只走 Istio Gateway（Go 版已知问题 #1 的修正）。
2. **配置默认值更友好**：`DB_*` 默认值与 docker-compose 完全一致，本地零环境变量启动（Go 版需显式注入）。
3. **免费获得的能力**：FastAPI 自动生成 OpenAPI 与交互式文档（`/docs`）；Pydantic 在边界层自动完成请求校验（对应 Go 手写 JSON decode + 字段校验）。
4. **Python 特有注意点**：类内方法名遮蔽内置类型（如 `list`）时，文件头需 `from __future__ import annotations`；环境存在代理变量时 httpx 需 `trust_env=False`（已在 commons 处理）。

## 目录结构速查

| 路径 | 说明 |
|---|---|
| `python-app/` | Item 服务 (六角架构, :8080) |
| `python-app2/` | Order 服务 (六角架构, :8081) |
| `python-events/` | 事件契约 (subject + payload) |
| `python-commons/` | 共享工具 (logging/httputil/middleware/metrics/database/httpclient/messaging/apperror) |
| `python-system-chart/` | 统一 Helm Chart |
| `istio-config/` | Istio 治理配置 |
| `deploy-istio.sh` | 一键部署/验证/测试/清理脚本 |
| `docker-compose.yml` | 本地开发依赖 (PostgreSQL × 2, NATS) |
