# python-system 从零搭建与部署完整指南

> 本文档基于项目实际代码编写，涵盖：项目结构解析、环境从零准备、VSCode（及兼容 IDE 如 Cursor / Windsurf / VSCodium）搭建步骤、本地运行、测试、以及 Docker / Kubernetes / Istio 部署全流程。
>
> 本项目是 `golang-system` 的 Python 同构实现（FastAPI + 六角架构 + 事件驱动），模块、接口、事件契约、数据表结构与 Go 版一一对应，可共享同一套基础设施与 Istio 治理配置。

---

## 目录

1. [项目概览](#1-项目概览)
2. [环境准备（从零开始）](#2-环境准备从零开始)
3. [VSCode IDE 搭建步骤](#3-vscode-ide-搭建步骤)
4. [初始化项目](#4-初始化项目)
5. [本地运行（开发模式）](#5-本地运行开发模式)
6. [验证系统功能（端到端测试）](#6-验证系统功能端到端测试)
7. [测试与代码质量](#7-测试与代码质量)
8. [运行部署](#8-运行部署)
9. [常见问题排查](#9-常见问题排查)
10. [附录：端口与配置速查表](#10-附录端口与配置速查表)
11. [附录：Go → Python 组件映射表](#11-附录go--python-组件映射表)

---

## 1. 项目概览

### 1.1 项目定位

`python-system` 是一个生产级 Python 微服务系统模板，采用**六角架构（Ports & Adapters）**和**事件驱动**设计模式，通过 **uv workspace** 管理多个包（对应 Go 的 `go.work` 工作区）。

### 1.2 模块组成

| 模块 | 类型 | 说明 |
|------|------|------|
| `python-app` | 微服务 | 商品服务（Item Service），端口 `:8080`，数据库 `app_db`（5432） |
| `python-app2` | 微服务 | 订单服务（Order Service），端口 `:8081`，数据库 `app2_db`（5433） |
| `python-commons` | 共享库 | 日志（structlog）、HTTP 中间件/响应信封、Metrics、asyncpg 连接池、HTTP 客户端、NATS 连接、错误处理 |
| `python-events` | 共享库 | 事件契约定义（Event 泛型信封、NATS Subject 常量、Payload 模型） |
| `python-system-chart` | Helm Chart | 整个系统的 Kubernetes 部署 Chart |
| `istio-config` | 配置 | Istio 服务网格治理配置（熔断、限流、网关） |

### 1.3 技术栈

- **语言**: Python 3.12（uv workspace 单仓库多包模式）
- **HTTP 框架**: FastAPI + Uvicorn（ASGI）
- **数据校验/配置**: Pydantic v2 / pydantic-settings（环境变量注入）
- **数据库**: PostgreSQL 16（asyncpg 原生 SQL + 连接池），Alembic 迁移工具
- **消息队列**: NATS 2.10（nats-py，Pub/Sub + Queue Group + Request-Reply）
- **日志**: structlog（DEV 控制台彩色输出 / PROD JSON 输出到 stdout）
- **监控**: prometheus-client（`/metrics` 端点，指标名与 Go 版一致）
- **测试/Lint**: pytest + pytest-asyncio / Ruff
- **部署**: Docker Compose / Helm / Kubernetes (RKE2) + Istio 服务网格

### 1.4 服务间通信

| 模式 | 方向 | 说明 |
|------|------|------|
| HTTP REST | app2 → app | 创建订单时同步校验商品是否存在且为 active |
| NATS Pub/Sub | app → app2 | 删除商品时自动取消关联的待处理订单（`item.deleted`） |
| NATS Pub/Sub | app2 → app | 创建订单后通知商品服务追踪引用（`order.created`） |
| NATS Req-Reply | app2 → app | 通过 NATS 同步查询商品（`item.get_by_id`，HTTP 替代方案） |

### 1.5 目录结构

```
python-system/
├── pyproject.toml              # uv workspace 根（ruff/pytest 配置也在此）
├── uv.lock                     # 锁定的依赖版本（需提交）
├── Makefile                    # 全部常用命令入口
├── docker-compose.yml          # 本地基础设施（PostgreSQL ×2 + NATS）
├── deploy-istio.sh             # Istio 一键部署/验证/测试/清理
├── .vscode/                    # IDE 配置（settings/launch/tasks）
├── python-events/              # 事件契约包
│   └── src/python_events/events.py
├── python-commons/             # 共享工具包
│   └── src/python_commons/{apperror,logging,httputil,middleware,metrics,database,httpclient,messaging}.py
├── python-app/                 # 商品服务（六角架构）
│   ├── Dockerfile
│   ├── alembic.ini + alembic/  # 数据库迁移（items 表）
│   ├── src/python_app/
│   │   ├── main.py             # 入口：加载配置→初始化日志→uvicorn 启动
│   │   ├── config.py           # pydantic-settings 环境变量配置
│   │   ├── app.py              # 组合根：依赖装配 + 中间件链 + 路由 + NATS 订阅
│   │   ├── domain/models.py    # 实体与 DTO（不含任何框架依赖）
│   │   ├── service/            # ports.py(接口) + item_service.py(业务逻辑)
│   │   ├── adapters/           # repository/postgres.py + messaging/nats.py
│   │   └── ports/http/handler.py  # REST 路由（驱动侧适配器）
│   └── tests/                  # 服务层单元测试（内存 fake，无需 DB/NATS）
├── python-app2/                # 订单服务（同构，多 client/item_client.py）
├── python-system-chart/        # Helm Chart
└── istio-config/               # IstioOperator + 熔断/限流/网关/路由 YAML
```

---

## 2. 环境准备（从零开始）

以下步骤以 Linux（Ubuntu/Debian 系）为例，macOS 使用 `brew` 替代 `apt`，Windows 建议使用 WSL2。

### 2.1 安装 Python 3.12+

```bash
# Ubuntu/Debian（若系统源版本不足，可用 deadsnakes 或直接用 uv 安装托管 Python）
sudo apt update
sudo apt install -y python3.12 python3.12-venv

python3 --version   # 应输出 Python 3.12.x
```

> 也可以跳过系统 Python，直接让 uv 管理 Python 版本（见 2.2，`uv python install 3.12`）。

### 2.2 安装 uv（Python 包/项目管理器）

uv 是 Astral 出品的 Rust 高速包管理器，统一管理虚拟环境、依赖锁定与 workspace，是本项目的唯一依赖管理工具：

```bash
# 官方安装脚本
curl -LsSf https://astral.sh/uv/install.sh | sh

# 生效并验证（安装器会提示把 ~/.local/bin 加入 PATH）
source ~/.bashrc 2>/dev/null || true
uv version

# 可选：让 uv 安装并管理 Python 3.12（无需系统 Python）
uv python install 3.12
```

### 2.3 安装 Docker 与 Docker Compose

```bash
sudo apt install -y docker.io docker-compose-v2

# 将当前用户加入 docker 组（免 sudo，重新登录后生效）
sudo usermod -aG docker $USER
newgrp docker

docker version
docker compose version
```

### 2.4 安装 Make 与基础工具

```bash
sudo apt install -y make git curl jq
```

### 2.5 （可选）安装部署工具

仅当需要部署到 Kubernetes 时安装：

```bash
# kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl

# Helm 3
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# istioctl（Istio 服务网格）
curl -L https://istio.io/downloadIstio | sh -
sudo cp istio-*/bin/istioctl /usr/local/bin/
```

---

## 3. VSCode IDE 搭建步骤

以下步骤同样适用于 Cursor、Windsurf、VSCodium 等 VSCode 兼容 IDE。

### 3.1 安装 VSCode

```bash
sudo apt install -y code
# 或从官网下载: https://code.visualstudio.com/
```

### 3.2 安装必装插件

打开 VSCode，进入扩展面板（`Ctrl+Shift+X`），搜索并安装：

| 插件 | ID | 用途 |
|------|-----|------|
| **Python**（官方） | `ms-python.python` | Python 语言支持（含 Pylance） |
| **Ruff** | `charliermarsh.ruff` | Lint + 格式化（保存时自动修复/整理 import） |
| **Python Debugger** | `ms-python.debugpy` | 调试器（随 Python 插件自动安装） |
| Makefile Tools | `ms-vscode.makefile-tools` | Makefile 目标可视化运行 |
| YAML | `redhat.vscode-yaml` | YAML 语法校验（K8s/Helm/Compose 文件） |
| Docker | `ms-azuretools.vscode-docker` | Dockerfile / Compose 管理 |
| Kubernetes | `ms-kubernetes-tools.vscode-kubernetes-tools` | K8s 资源管理（部署阶段用） |
| Even Better TOML | `tamasfe.even-better-toml` | pyproject.toml 语法支持 |

### 3.3 工作区设置（已随仓库提交）

`.vscode/settings.json` 已配置好，要点：

- **单一虚拟环境**：`python.defaultInterpreterPath` 指向根目录 `.venv`（uv workspace 把所有包安装到这一个环境中，跨包跳转/补全开箱即用）；
- `python.analysis.extraPaths` 补充了四个包的 `src` 目录，保证 editable 安装之外的静态解析；
- 保存时用 Ruff 自动格式化 + 整理 import（`source.organizeImports.ruff`）；
- 测试资源管理器启用 pytest。

> **关键点**：与 Go 的 `go.work` 一样，请用 VSCode 打开**项目根目录**（而非单个子包），Pylance 才能获得跨包跳转能力。

### 3.4 调试配置（已随仓库提交）

`.vscode/launch.json` 提供三个配置：

1. **调试 python-app (商品服务 :8080)**：以 `python_app.main` 模块启动 debugpy，注入完整开发环境变量；
2. **调试 python-app2 (订单服务 :8081)**：同上，另注入 `ITEM_SERVICE_URL=http://localhost:8080`；
3. **同时调试两个服务**（compound）：一键双开，`stopAll` 统一停止。

> **注意**：配置完全走环境变量（无 .env 加载逻辑），launch.json 中的数据库账号与 `docker-compose.yml` 保持一致（app_user/app_password、app2_user/app2_password）。

### 3.5 任务配置（已随仓库提交）

`.vscode/tasks.json` 将常用 Make 命令集成到 `Ctrl+Shift+B`（默认构建 = 安装依赖）：

- `make: 启动基础设施`（docker compose up -d）
- `make: 数据库迁移`（make migrate）
- `make: 安装依赖`（make install，默认构建任务）
- `make: 测试`（make test，默认测试任务）
- `make: Lint`（make lint）

### 3.6 验证 IDE 环境

1. 打开项目根目录：`code /home/darrell/workspace/python-system`
2. 首次打开时确认右下角解释器为 `.venv/bin/python`（若没有，先执行第 4 章 `make install`）
3. 打开 `python-app/src/python_app/service/item_service.py`，确认无红线报错
4. 按住 `Ctrl` 点击 `python_commons` / `python_events` 中的引用，确认可跨包跳转
5. 打开测试文件，点击函数上方的 `Run Test` 按钮确认测试可运行

---

## 4. 初始化项目

```bash
# 1. 克隆项目
git clone <仓库地址> python-system
cd python-system

# 2. 安装全部 workspace 依赖（创建根 .venv 并生成/校验 uv.lock）
make install
# 等价于: uv sync --all-packages

# 3. 验证：lint + 单元测试（不需要数据库/NATS）
make lint
make test
```

> **uv workspace 说明**：根 `pyproject.toml` 的 `[tool.uv.workspace]` 声明 4 个成员包；`python-app` / `python-app2` 通过 `[tool.uv.sources]` 以 **workspace 本地路径** 依赖 `python-commons` / `python-events`（editable），修改共享库后立即生效，无需发布版本——对应 Go 版的 `go.work` + `replace` 指令。

---

## 5. 本地运行（开发模式）

### 5.1 启动基础设施（数据库 + 消息队列）

`docker-compose.yml` 只包含基础设施（2 个 PostgreSQL + NATS），应用服务在本地以原生进程运行：

```bash
docker compose up -d

# 确认三个容器健康
docker compose ps
# python-app-db    postgres:16-alpine   Up (healthy)   0.0.0.0:5432->5432/tcp
# python-app2-db   postgres:16-alpine   Up (healthy)   0.0.0.0:5433->5432/tcp
# python-nats      nats:2.10-alpine     Up (healthy)   0.0.0.0:4222->4222/tcp, 0.0.0.0:8222->8222/tcp
```

### 5.2 执行数据库迁移（Alembic）

```bash
make migrate
# 等价于对两个库分别执行 alembic upgrade head：
#   app_db  ← python-app/alembic/versions   (items 表)
#   app2_db ← python-app2/alembic/versions  (orders + order_items 表)

# 查看当前迁移版本
make migrate-version
```

其他迁移命令：

```bash
make migrate-down COUNT=1              # 回滚 1 个版本（alembic downgrade -1）
make migrate-create NAME=add_xxx       # 在两个服务下各生成一个空迁移文件
```

> **原理**：每个服务的 `alembic/env.py` 从与运行时相同的 `DB_*` 环境变量构建连接串（默认值与 docker-compose 一致），因此本地开箱即用；对其他环境迁移时先 `export DB_HOST=... DB_PASSWORD=...` 再执行 `make migrate`。

### 5.3 启动微服务

**方式 A：VSCode 调试启动（推荐开发时使用）**

先确保 5.1/5.2 完成，然后按 `F5` 选择"同时调试两个服务"复合配置。

**方式 B：命令行启动**

```bash
# 终端 1：商品服务（:8080）
make run-app
# 等价于: uv run --package python-app python -m python_app.main

# 终端 2：订单服务（:8081）
make run-app2
# 等价于: uv run --package python-app2 python -m python_app2.main
```

> 配置的默认值与 docker-compose 完全一致（`python-app` 默认连 `localhost:5432/app_db`，`python-app2` 默认连 `localhost:5433/app2_db`），本地无需注入任何环境变量即可启动——这点比 Go 版更省心。

### 5.4 验证服务运行

```bash
curl http://localhost:8080/admin/health/readiness   # {"success":true,"data":{"status":"ok"}}
curl http://localhost:8081/admin/health/readiness   # {"success":true,"data":{"status":"ok"}}
curl http://localhost:8080/metrics                  # Prometheus 指标
# FastAPI 自带的交互式 API 文档（浏览器打开）：
#   http://localhost:8080/docs   http://localhost:8081/docs
# NATS 监控页（浏览器打开）：http://localhost:8222
```

---

## 6. 验证系统功能（端到端测试）

完整走一遍"创建商品 → 创建订单 → 删除商品 → 订单自动取消"的事件驱动流程：

```bash
# 第 1 步：创建商品
ITEM_ID=$(curl -s -X POST http://localhost:8080/rest/v1/items \
  -H "Content-Type: application/json" \
  -d '{"name": "widget A", "description": "a quality component", "price": 9.99, "tags": ["demo"]}' \
  | jq -r '.data.id')
echo "created item: $ITEM_ID"

# 第 2 步：创建订单（价格取自 Item 目录价；app2 HTTP 校验商品存在且为 active）
ORDER_ID=$(curl -s -X POST http://localhost:8081/rest/v1/orders \
  -H "Content-Type: application/json" \
  -d "{\"note\": \"first order\", \"items\": [{\"item_id\": \"$ITEM_ID\", \"quantity\": 2}]}" \
  | jq -r '.data.id')
echo "created order: $ORDER_ID"

# 第 3 步：删除商品（outbox → JetStream item.deleted）
curl -s -X DELETE "http://localhost:8080/rest/v1/items/$ITEM_ID" -o /dev/null -w "%{http_code}\n"

# 第 4 步：稍等片刻，验证订单已被自动取消（app2 消费事件并按 DB 查询 pending 订单）
sleep 2
curl -s "http://localhost:8081/rest/v1/orders/$ORDER_ID" | jq '.data.status'
# 预期输出: "canceled"
```

其他常用调用：

```bash
# 列表（分页 + 状态过滤）
curl -s "http://localhost:8080/rest/v1/items?offset=0&limit=20&status=active" | jq

# 更新商品（部分更新）
curl -s -X PATCH "http://localhost:8080/rest/v1/items/$ITEM_ID" \
  -H "Content-Type: application/json" -d '{"status": "archived"}' | jq

# 手动取消订单
curl -s -X DELETE "http://localhost:8081/rest/v1/orders/$ORDER_ID" -o /dev/null -w "%{http_code}\n"
```

> 所有响应均为统一信封：成功 `{"success": true, "data": ...}`，失败 `{"success": false, "error": "..."}`。

---

## 7. 测试与代码质量

```bash
# 运行全部单元测试（pytest-asyncio auto 模式，服务层用内存 fake，无需 DB/NATS）
make test

# 单包测试 + 覆盖率
uv run pytest python-app/tests -v --cov=python_app --cov-report=html
# （需先 uv add --group dev pytest-cov）

# Lint + 格式检查（Ruff：E/F/I/UP/B/SIM 规则集）
make lint

# 自动修复 + 格式化
make format

# 完整流水线（lint + test）
make all
```

VSCode 中：测试函数上方的 `Run Test | Debug Test` 按钮可直接运行/调试单个测试；`Ctrl+Shift+B` 运行默认构建任务。

---

## 8. 运行部署

部署提供三种路径，按场景选择：

| 场景 | 方式 | 章节 |
|------|------|------|
| 本地一体化体验 | Docker Compose（仅基础设施）+ 本地进程 | 8.1 |
| 测试/预发 K8s 集群 | Docker 镜像 + Helm Chart | 8.2 |
| 生产 RKE2 集群 + 服务网格 | Helm + Istio 自动化脚本 | 8.3 |

### 8.1 本地一体化运行

即第 5 章流程的封装：

```bash
make docker-up    # 启动基础设施并等待就绪
make migrate      # 数据库迁移
make run-app      # 终端 1
make run-app2     # 终端 2
make docker-down  # 停止基础设施
```

### 8.2 Docker 镜像 + Kubernetes/Helm 部署

**前置条件**：可用的 K8s 集群（kind / k3s / minikube / RKE2 均可）、kubectl、helm。

**Step 1：构建并推送镜像**

两个服务的 `Dockerfile` 已随仓库提供（多阶段：`ghcr.io/astral-sh/uv:python3.12` 构建 → `python:3.12-slim` 运行时，非 root 用户）：

```bash
# 构建上下文必须是仓库根目录（要 COPY workspace 共享包与 uv.lock）
docker build -f python-app/Dockerfile  -t ghcr.io/<org>/python-app:v1.0.0 .
docker build -f python-app2/Dockerfile -t ghcr.io/<org>/python-app2:v1.0.0 .

docker push ghcr.io/<org>/python-app:v1.0.0
docker push ghcr.io/<org>/python-app2:v1.0.0

# 本地构建（latest 标签）
make docker-build
```

**Step 2：修改 `python-system-chart/values.yaml`**

```yaml
global:
  imageRegistry: ghcr.io          # 你的镜像仓库（留空则直接用 repository:tag）
pythonApp:
  image: { repository: <org>/python-app, tag: v1.0.0 }
pythonApp2:
  image: { repository: <org>/python-app2, tag: v1.0.0 }
postgresApp:
  password: <强密码>               # 生产必须修改 change-me
postgresApp2:
  password: <强密码>
```

**Step 3：部署**

```bash
make helm-template   # 本地渲染检查（可选）
make helm-install    # 部署到 python-system 命名空间

# 或手动:
helm install python-system ./python-system-chart \
  --namespace python-system --create-namespace
```

**Step 4：数据库迁移（K8s 环境）**

镜像内置了 Alembic 与迁移文件，直接在 Pod 内执行：

```bash
kubectl -n python-system exec deploy/python-app -- \
  python -m alembic -c python-app/alembic.ini upgrade head
kubectl -n python-system exec deploy/python-app2 -- \
  python -m alembic -c python-app2/alembic.ini upgrade head
```

**Step 5：访问与验证**

```bash
kubectl -n python-system port-forward svc/python-app 8080:8080 &
kubectl -n python-system port-forward svc/python-app2 8081:8081 &
curl http://localhost:8080/admin/health/readiness
curl http://localhost:8081/admin/health/readiness
```

**卸载**：

```bash
make helm-uninstall
```

### 8.3 RKE2 + Istio 生产部署（一键自动化）

项目提供 `deploy-istio.sh` 自动化脚本和完整的 Makefile Istio 命令组，适用于 RKE2 集群。

**前置条件**：RKE2 集群可用，且已安装 `kubectl`、`helm`、`istioctl`。

**方式 A：一键脚本（推荐）**

```bash
chmod +x deploy-istio.sh

# 完整安装：Istio + 微服务 + 服务治理 + 可观测性 + 验证 + 迁移
./deploy-istio.sh install

# 分步执行也可以：
./deploy-istio.sh istio           # 仅安装 Istio
./deploy-istio.sh microservices   # 仅部署微服务（含数据库迁移）
./deploy-istio.sh governance      # 仅配置熔断/限流/网关
./deploy-istio.sh observability   # 仅安装 Kiali/Prometheus/Grafana/Jaeger
./deploy-istio.sh verify          # 验证部署
./deploy-istio.sh test            # 运行治理测试（fortio 压测熔断/限流）
./deploy-istio.sh cleanup         # 清理环境
```

**方式 B：Makefile 命令**

```bash
make istio-all
# 等价于: istio-install → istio-deploy → istio-governance → istio-verify
```

**脚本执行内容说明**：

1. `istioctl install -f istio-config/istio-config.yaml` 安装控制面（全局 mTLS、1% 链路采样、JSON access log 到 stdout）
2. 给 `default` 命名空间打 `istio-injection=enabled` 标签开启 Sidecar 自动注入
3. `helm upgrade --install` 部署两个微服务（自动注入 istio-proxy），并在 Pod 内执行 Alembic 迁移
4. 应用治理配置：
   - `destination-rule-circuit-breaking.yaml`：熔断（连续 5 次 5xx/网关错误熔断 30s，最多驱逐 50%）+ 连接池 + LEAST_CONN 负载均衡 + v1/v2 子集
   - `envoy-filter-rate-limiting.yaml`：本地令牌桶限流（app: 100 桶/10 QPS；app2: 50 桶/5 QPS，超限 429）+ 服务间超时重试
   - `gateway.yaml` + `virtual-service-gateway.yaml`：南北向 API 网关（路径路由、CORS、超时 30s、重试 3 次、默认 404、TLS + cert-manager）
5. 安装 Kiali / Prometheus / Grafana / Jaeger 可观测性套件

**访问外部流量**：

```bash
# 获取 Ingress Gateway 地址
INGRESS_IP=$(kubectl get svc istio-ingressgateway -n istio-system \
  -o jsonpath='{.status.loadBalancer.ingress[0].ip}')

# 通过网关访问（Host 头匹配 gateway.yaml 中配置的域名）
curl http://$INGRESS_IP/rest/v1/items  -H "Host: api.example.com"
curl http://$INGRESS_IP/rest/v1/orders -H "Host: api.example.com"

# 打开可观测性面板
make istio-dashboard
# Kiali: http://localhost:20001  Grafana: http://localhost:3000
# Jaeger: http://localhost:16686  Prometheus: http://localhost:9090
```

### 8.4 生产上线检查清单

- [ ] `APP_MODE=PROD`（JSON 结构化日志到 stdout，由 Fluent Bit 采集；Chart 默认已设置）
- [ ] 所有数据库使用强密码，通过 Kubernetes Secret / External Secrets + Vault 注入（Chart 中 `postgresApp.password` 仅为占位）
- [ ] 配置资源 requests/limits 与 HPA（Chart values 已内置：2~10 副本，CPU 80%）
- [ ] 配置 CORS 白名单（`CORS_ALLOWED_ORIGINS` 不要使用 `*`；PROD 模式下配置校验会输出 WARNING）
- [ ] 启用 TLS：网关层用 cert-manager（`gateway.yaml`）；服务间 mTLS 由 Istio 自动完成；如需应用层直连 TLS，设置 `TLS_ENABLED=true` + `TLS_CERT_FILE`/`TLS_KEY_FILE`
- [ ] NATS JetStream 开启持久化（Chart 已挂 PVC）；应用侧 Outbox + JetStream durable consumer 已落地
- [ ] 覆盖 `AUTH_ENABLED` / `JWT_SECRET`（经 Secret `python-system-secrets` 注入）
- [ ] DB 密码经 Secret 注入，勿把明文写进 Deployment env
- [ ] 确认只启用 Istio Gateway 一个入口（本 Chart `ingress.enabled` 默认 `false`，避免双入口绕过 Mesh 治理）
- [ ] Prometheus 抓取 `/metrics` 端点（指标名与 Go 版一致，可复用同一套 Grafana 看板与告警）

---

## 9. 常见问题排查

| 问题 | 原因与解决 |
|------|-----------|
| `uv sync` 下载依赖慢/失败 | 配置镜像源：`export UV_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple` 后重试 |
| 服务启动报数据库连接失败 | 确认 `docker compose ps` 三个容器都 healthy；自定义账号时用环境变量覆盖 `DB_USER`/`DB_PASSWORD`/`DB_NAME`/`DB_PORT` |
| 服务启动报 NATS 连接失败 | commons 的 `messaging.connect` 自带 10 次重试（每秒 1 次），一般等 NATS 起来后自动恢复；持续失败检查 4222 端口 |
| 创建订单返回 500 且日志有 SOCKS/代理字样 | 环境设置了 `ALL_PROXY` 等代理变量。commons 的 `ServiceClient` 已设 `trust_env=False` 不受影响；若自行 new httpx 客户端需同样处理 |
| `make migrate` 报连接被拒绝 | 确认 compose 已启动且端口映射 5432/5433 未被本机其他 Postgres 占用：`sudo lsof -i :5432` |
| VSCode 跨包跳转/补全失效 | 确认打开的是项目根目录；确认解释器选择为根 `.venv`；`Ctrl+Shift+P → Python: Restart Language Server` |
| 调试时断点不命中 | 确认安装了 `ms-python.debugpy`；launch.json 中 `justMyCode: false` 已设置，可断入第三方包 |
| 类里定义了 `list` 方法后其他注解报 `TypeError: 'function' object is not subscriptable` | 类体内方法名遮蔽内置类型，在文件头加 `from __future__ import annotations`（本仓库已处理） |
| 端口被占用（8080/8081/5432/4222） | `sudo lsof -i :<port>` 找到进程并停止，或修改 docker-compose 端口映射 |
| K8s 中 Pod 一直 CrashLoopBackOff | `kubectl logs <pod>` 查看，多为数据库未就绪或密码不匹配；检查 values.yaml 密码；迁移未执行会导致查询表不存在 |
| Istio 注入未生效 | 确认命名空间标签：`kubectl get ns default --show-labels`，应有 `istio-injection=enabled`；已运行的 Pod 需重启才会注入 |
| 镜像构建失败 `uv sync --frozen` 报错 | 本地先执行 `make install` 更新 `uv.lock` 并提交，保证锁文件与 pyproject 一致 |

---

## 10. 附录：端口与配置速查表

### 端口

| 服务 | 端口 | 说明 |
|------|------|------|
| python-app | 8080 | 商品服务 HTTP API（`/rest/v1/items`），文档 `/docs` |
| python-app2 | 8081 | 订单服务 HTTP API（`/rest/v1/orders`），文档 `/docs` |
| PostgreSQL (app_db) | 5432 | 商品库（app_user / app_password） |
| PostgreSQL (app2_db) | 5433 | 订单库（app2_user / app2_password） |
| NATS | 4222 | 消息总线客户端端口 |
| NATS Monitoring | 8222 | NATS 监控页面 |
| /metrics | 同服务端口 | Prometheus 指标端点 |
| /admin/health/liveness、readiness | 同服务端口 | 健康探针（K8s probe 已配置） |

### 核心环境变量

| 变量 | 默认值（app / app2） | 说明 |
|------|----------------------|------|
| `APP_PORT` | 8080 / 8081 | HTTP 监听端口 |
| `APP_MODE` | DEV | `DEV` 彩色控制台日志 / `PROD` JSON 日志 |
| `APP_NAME` | python-app / python-app2 | 服务名 |
| `LOG_LEVEL` | info | debug / info / warning / error |
| `DB_HOST` / `DB_PORT` | localhost / 5432 / 5433 | PostgreSQL 地址 |
| `DB_USER` / `DB_PASSWORD` / `DB_NAME` | 见 config.py | 数据库凭据（默认与 compose 一致） |
| `DB_SSLMODE` | disable | 传入 DSN query（asyncpg 原生支持） |
| `NATS_URL` | nats://localhost:4222 | NATS 连接地址 |
| `QUEUE_GROUP` | python-app-queue / python-app2-queue | NATS 队列组（多实例负载均衡、防重复消费） |
| `ITEM_SERVICE_URL` | http://localhost:8080 | （仅 app2）商品服务地址 |
| `TLS_ENABLED` / `TLS_CERT_FILE` / `TLS_KEY_FILE` | false | uvicorn HTTPS 配置 |
| `CORS_ALLOWED_ORIGINS` / `CORS_ALLOWED_METHODS` / `CORS_ALLOWED_HEADERS` / `CORS_ALLOW_CREDENTIALS` | `*` 等 | CORS 配置，逗号分隔（PROD 必须显式指定） |

### Makefile 命令速查

```bash
make help              # 查看全部命令
make all               # lint + test
make install           # uv sync --all-packages
make docker-up/-down   # 启停基础设施
make migrate           # 数据库迁移（alembic upgrade head ×2）
make run-app / run-app2
make test / lint / format / clean
make docker-build      # 构建两个服务镜像
make helm-template / helm-install / helm-uninstall
make istio-all         # Istio 一键部署（install + deploy + governance + verify）
```

---

## 11. 附录：Go → Python 组件映射表

| 维度 | golang-system | python-system |
|------|---------------|---------------|
| 工作区 | `go.work` + 4 module | uv workspace + 4 package（根 `.venv`） |
| HTTP 框架 | go-chi/chi v5 | FastAPI + Uvicorn（ASGI） |
| 配置 | 手写 env 读取（`os.Getenv`） | pydantic-settings（类型安全 + PROD 安全警告） |
| 数据模型 | struct + json tag | Pydantic v2 BaseModel |
| 接口（端口） | Go interface | `typing.Protocol` |
| 依赖注入 | 组合根手工装配（`app.go`） | 组合根手工装配（`app.py` + lifespan） |
| DB 驱动 | pgx/v5 + pgxpool | asyncpg + Pool（同款原生 SQL） |
| DB 迁移 | golang-migrate（SQL 文件） | Alembic（Python 迁移文件，`op.execute` 原生 SQL） |
| 消息队列 | nats.go | nats-py（Pub/Sub、Queue Group、Request-Reply 一一对应） |
| 日志 | zerolog（DEV console / PROD JSON） | structlog（ConsoleRenderer / JSONRenderer） |
| Metrics | promhttp + 自定义中间件 | prometheus-client + 纯 ASGI 中间件（指标名相同） |
| 中间件链 | chi middleware | Starlette/纯 ASGI middleware（CORS→RequestID→Auth→MaxBody→ContentType→Metrics→Logging） |
| 统一响应 | `httputil.JSON{success,data,error}` | 同款 JSON 信封（`httputil.ok/created/error`） |
| 错误模型 | `apperror.AppError{code,message}` | `apperror.AppError(status_code,message)` + FastAPI 异常处理器 |
| 可靠发事件 | Outbox / JetStream（按 Go 版对齐） | Transactional Outbox + JetStream relay + durable ack |
| 服务间 HTTP | 自研 `httpclient`（解信封） | `ServiceClient`（httpx，解信封 + 错误映射） |
| 测试 | `go test -race`（内存 fake） | pytest + pytest-asyncio（内存 fake） |
| Lint | golangci-lint | Ruff（E/F/I/UP/B/SIM） |
| 容器镜像 | 多阶段 go build → alpine | 多阶段 uv sync → python:3.12-slim（非 root） |
| 编排/治理 | Helm Chart + Istio | 同款（服务名 python-app/python-app2） |
