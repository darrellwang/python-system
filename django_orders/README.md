# Django 订单管理系统

基于 **Django 5.1 + Django REST Framework** 的最简订单管理系统，遵循 Django 项目最佳实践（独立 app、DRF ViewSet/Router、配置分离、可切换数据库）。

## 功能
- 商品（Product）的增删改查
- 订单（Order）的增删改查，支持嵌套订单项（OrderItem）
- 创建订单时自动记录下单单价并汇总总金额
- Django Admin 后台管理
- 分页、JSON 渲染

## 目录结构
```
django_orders/
├── manage.py
├── project/            # 项目配置（settings / urls / wsgi / asgi）
└── orders/             # 业务 app
    ├── models.py       # Product / Order / OrderItem
    ├── serializers.py  # DRF 序列化
    ├── views.py        # ViewSet
    ├── urls.py         # Router 路由
    └── admin.py        # 后台
```

## 安装与运行
```bash
cd django_orders
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # 可选，用于后台
python manage.py runserver
```

## API 示例
```bash
# 创建商品
curl -X POST http://127.0.0.1:8000/api/products/ \
  -H "Content-Type: application/json" \
  -d '{"name":"键盘","price":"199.00","stock":50}'

# 创建订单（含订单项）
curl -X POST http://127.0.0.1:8000/api/orders/ \
  -H "Content-Type: application/json" \
  -d '{"customer_name":"张三","customer_email":"z@x.com","status":"pending","items":[{"product":1,"quantity":2}]}'

# 列表查询
curl http://127.0.0.1:8000/api/orders/
curl http://127.0.0.1:8000/api/products/
```

## 配置
通过环境变量（python-decouple）覆盖：`SECRET_KEY`、`DEBUG`、`ALLOWED_HOSTS`。

### 数据库切换
通过 `DATABASE_URL` 环境变量切换数据库（使用 dj-database-url 解析）：
```bash
# 默认 SQLite（可省略）
export DATABASE_URL=sqlite:///db.sqlite3
# PostgreSQL
export DATABASE_URL=postgres://user:pass@localhost:5432/orders
# MySQL
export DATABASE_URL=mysql://user:pass@localhost:3306/orders
```

## 测试
```bash
pip install -r requirements-dev.txt
python manage.py test            # Django 自带测试运行器
# 或 pytest
pytest
```

## Docker
```bash
# 使用默认 SQLite 镜像
docker build -t django-orders .
docker run -p 8000:8000 django-orders

# 使用 docker-compose 启动 PostgreSQL 版本（自动迁移）
docker compose up --build
```

