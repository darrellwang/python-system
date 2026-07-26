# Flask 订单管理系统

基于 **Flask 3 + Flask-SQLAlchemy + Flask-Migrate + Marshmallow** 的最简订单管理系统，遵循 Flask 最佳实践（应用工厂模式、Blueprint 模块路由、共享扩展、Marshmallow 序列化校验）。

## 功能
- 商品（Product）完整 CRUD
- 订单（Order）创建/查询/更新状态/删除，含嵌套订单项（OrderItem）
- 创建订单时校验商品存在，自动记录下单单价并汇总总金额
- 提供 `init-db` 命令创建表（也可使用 Flask-Migrate 进行版本化迁移）

## 目录结构
```
flask_orders/
├── run.py            # 入口 + Flask CLI 命令（init-db）
├── config.py         # 配置
└── app/
    ├── __init__.py   # 应用工厂 create_app
    ├── extensions.py # 共享扩展(db / migrate)
    ├── models.py     # ORM 模型
    ├── schemas.py    # Marshmallow 模式
    └── routes.py     # Blueprint 路由
```

## 安装与运行
```bash
cd flask_orders
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 方式一：使用内置命令建表
flask --app run.py init-db

# 方式二：使用 Flask-Migrate（推荐生产）
flask --app run.py db init
flask --app run.py db migrate -m "init"
flask --app run.py db upgrade

flask --app run.py run --port 5000
```

## API 示例
```bash
# 创建商品
curl -X POST http://127.0.0.1:5000/api/products \
  -H "Content-Type: application/json" \
  -d '{"name":"显示器","price":899.0,"stock":20}'

# 创建订单
curl -X POST http://127.0.0.1:5000/api/orders \
  -H "Content-Type: application/json" \
  -d '{"customer_name":"王五","customer_email":"w@x.com","status":"pending","items":[{"product_id":1,"quantity":1}]}'

# 列表查询
curl http://127.0.0.1:5000/api/orders
```

## 配置
通过环境变量（python-decouple）覆盖：`SECRET_KEY`、`DATABASE_URL`。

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
测试使用内存 SQLite（`:memory:`）隔离数据库，并在应用上下文中自动建表/清表。

## Docker
```bash
# 默认 SQLite 镜像
docker build -t flask-orders .
docker run -p 5000:5000 flask-orders

# docker-compose 启动 PostgreSQL 版本（自动 init-db）
docker compose up --build
```

