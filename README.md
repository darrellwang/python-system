# Python 订单管理系统（三技术栈）

本目录包含三套「最简订单管理系统」实现，分别基于三种 Python Web 技术栈，
数据模型与功能保持一致，便于对比学习：

| 子目录 | 技术栈 | 关键特性 |
| --- | --- | --- |
| `django_orders/` | Django 5.1 + DRF | 独立 app、ViewSet/Router、Admin 后台、python-decouple 配置 |
| `fastapi_orders/` | FastAPI + SQLAlchemy 2.0 + Pydantic v2 | 应用入口、依赖注入、分层 CRUD、APIRouter、自动 API 文档 |
| `flask_orders/` | Flask 3 + Flask-SQLAlchemy + Marshmallow | 应用工厂、Blueprint、共享扩展、Marshmallow 校验 |

## 统一数据模型
- **Product（商品）**：名称、单价、库存
- **Order（订单）**：客户姓名/邮箱、状态（pending/paid/shipped/completed/cancelled）、总金额
- **OrderItem（订单项）**：归属订单、商品、数量、下单单价；创建订单时自动汇总总金额

## 快速开始
进入对应子目录，按各自 `README.md` 安装依赖并启动即可。三套系统均默认使用 SQLite，零外部依赖即可运行。
