# FastAPI 订单管理系统

基于 **FastAPI + SQLAlchemy 2.0 + Pydantic v2** 的最简订单管理系统，遵循 FastAPI 最佳实践（应用工厂、依赖注入获取 DB Session、分层 CRUD、APIRouter 模块化路由、Pydantic 校验）。

## 功能
- 商品（Product）完整 CRUD
- 订单（Order）创建/查询/更新状态/删除，含嵌套订单项（OrderItem）
- 创建订单时校验商品存在，自动记录下单单价并汇总总金额
- 自动生成交互式 API 文档（Swagger UI / ReDoc）

## 目录结构
```
fastapi_orders/
├── app/
│   ├── main.py        # 应用入口、路由注册、建表
│   ├── config.py      # pydantic-settings 配置
│   ├── database.py    # 引擎 / Session / Base / get_db 依赖
│   ├── models.py      # SQLAlchemy ORM
│   ├── schemas.py     # Pydantic 请求/响应模型
│   ├── crud.py        # 数据访问层
│   └── routers/       # 模块化路由（products / orders）
└── requirements.txt
```

## 安装与运行
```bash
cd fastapi_orders
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
启动后访问：
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

## API 示例
```bash
# 创建商品
curl -X POST http://127.0.0.1:8000/products \
  -H "Content-Type: application/json" \
  -d '{"name":"鼠标","price":99.0,"stock":30}'

# 创建订单
curl -X POST http://127.0.0.1:8000/orders \
  -H "Content-Type: application/json" \
  -d '{"customer_name":"李四","customer_email":"l@x.com","status":"pending","items":[{"product_id":1,"quantity":3}]}'

# 列表查询
curl http://127.0.0.1:8000/orders
```

## 配置
通过环境变量或 `.env` 文件配置：`APP_NAME`、`DATABASE_URL`、`DEBUG`。

### 数据库切换
默认使用 SQLite（`orders.db`）；设置 `DATABASE_URL` 即可切换：
```bash
# PostgreSQL
export DATABASE_URL=postgres://user:pass@localhost:5432/orders
# MySQL
export DATABASE_URL=mysql://user:pass@localhost:3306/orders
```

## 测试
```bash
pip install -r requirements-dev.txt
pytest
```
测试使用内存 SQLite 隔离数据库，通过依赖覆盖 `get_db`，不污染业务数据。

## Docker
```bash
# 默认 SQLite 镜像
docker build -t fastapi-orders .
docker run -p 8000:8000 fastapi-orders

# docker-compose 启动 PostgreSQL 版本
docker compose up --build
```

