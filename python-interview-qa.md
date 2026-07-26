# Python 面试问题集与答案（含架构篇）

> 结合本仓库的 `django_orders` / `fastapi_orders` / `flask_orders` 三个订单系统示例，覆盖 Python 基础、并发、Web 框架、数据库、测试与**架构设计**。

---

## 一、Python 语言基础

### 1. 可变对象与不可变对象？哪些是可变的？
- 不可变：`int`、`float`、`str`、`tuple`、`frozenset`、`bytes`
- 可变：`list`、`dict`、`set`、`bytearray`、自定义类实例
- 面试陷阱：函数默认参数使用可变对象（如 `def f(x=[])`）会在多次调用间共享，应使用 `None` 占位。

### 2. 深浅拷贝的区别？
- 浅拷贝（`copy.copy`）：只复制外层对象，内部嵌套对象仍为引用。
- 深拷贝（`copy.deepcopy`）：递归复制所有层级，完全独立。
- 例：拷贝含 `list` 的 `dict`，浅拷贝后修改内层 `list` 会影响原对象。

### 3. `*args` 和 `**kwargs` 的作用？
- `*args` 收集位置参数为元组；`**kwargs` 收集关键字参数为字典。常用于装饰器、包装函数透传参数。

### 4. 装饰器原理与示例？
函数在 Python 是一等公民，装饰器是接收函数、返回新函数的高阶函数：
```python
def log(func):
    def wrapper(*args, **kwargs):
        print(f"call {func.__name__}")
        return func(*args, **kwargs)
    return wrapper
```
类装饰器实现 `__call__`，常用场景：权限校验、缓存、事务、耗时统计。

### 5. 生成器与迭代器的区别？
- 迭代器：实现 `__iter__`/`__next__`，惰性取值，省内存。
- 生成器：用 `yield` 或生成器表达式创建，本质是迭代器，状态自动挂起/恢复。
- 适用：处理大文件、流式数据、无限序列。

### 6. 列表推导式 vs `map`/`filter`？
列表推导式可读性更好、可嵌套条件；`map`/`filter` 返回迭代器（惰性）。生成器表达式 `(x for x in ...)` 比列表推导更省内存。

### 7. GIL（全局解释器锁）是什么？影响与规避？
- CPython 的 GIL 保证同一时刻只有一个线程执行字节码，保护对象内存安全。
- 影响：CPU 密集型多线程无法利用多核；I/O 密集型不受影响（等待时释放 GIL）。
- 规避：CPU 密集用 `multiprocessing`/C 扩展（`numpy`）/或其它解释器（PyPy/Jython）；I/O 密集用 `asyncio` 或线程池。

---

## 二、并发与异步

### 8. 进程、线程、协程的区别与选型？
- 进程：独立内存，开销大，适合 CPU 密集、强隔离。
- 线程：共享内存，GIL 限制 CPU 并行，适合 I/O 并发。
- 协程（asyncio）：单线程内用户态调度，海量连接、高 I/O 并发（如网关、爬虫）。

### 9. `async`/`await` 与事件循环？
```python
import asyncio
async def fetch():
    await asyncio.sleep(1)
    return "ok"
asyncio.run(fetch())
```
- `async def` 定义协程；`await` 挂起等待可等待对象（coroutine / Task / Future）。
- 事件循环驱动任务调度；`asyncio.gather` 并发，`asyncio.create_task` 创建任务。
- FastAPI 正是基于 `asyncio` + ASGI，天然适配高并发 I/O。

### 10. 线程安全与锁？
- `threading.Lock`（互斥）、`RLock`（可重入）、`Semaphore`（限流）、`Condition`。
- 共享状态（如全局计数器、连接池）必须加锁或用 `queue.Queue`（线程安全）。
- 数据库写入由事务（ACID）保证原子性，比应用层锁更可靠。

### 11. 如何给一个同步阻塞调用（如 DB 驱动）接入 asyncio？
用 `run_in_executor` 把阻塞调用丢到线程池，避免阻塞事件循环：
```python
await asyncio.get_running_loop().run_in_executor(None, blocking_db_call)
```
（注：现代 `asyncpg`/`psycopg` 提供原生异步驱动，可 `await`。）

---

## 三、Web 框架（结合本项目）

### 12. Django / FastAPI / Flask 的核心差异与选型？
| 维度 | Django | FastAPI | Flask |
| --- | --- | --- | --- |
| 定位 | 全栈" batteries-included" | 现代异步 API 框架 | 轻量微框架 |
| 异步 | 部分支持（ASGI） | 原生 `async`/`await` | 同步（可加 gevent） |
| 数据校验 | DRF Serializer / Forms | Pydantic（自动校验+文档） | 手动 / Marshmallow |
| ORM | Django ORM（自带） | 任意（常用 SQLAlchemy） | 任意（常用 Flask-SQLAlchemy） |
| 文档 | 需 `drf-spectacular` | 自带 Swagger/ReDoc | 需扩展 |
| 适用 | 后台/CMS/中大型业务 | 高性能 API/微服务 | 小型服务/原型/学习 |

### 13. 本项目三层框架的实现映射
- **Django**：`orders/models.py`(ORM) → `serializers.py`(校验) → `views.py`(ViewSet) → `urls.py`(Router)，Admin 后台开箱即用。
- **FastAPI**：`models.py`(SQLAlchemy) → `schemas.py`(Pydantic) → `crud.py`(数据访问) → `routers/`(APIRouter) → `main.py`(依赖注入 `get_db`)。
- **Flask**：`models.py` → `schemas.py`(Marshmallow) → `routes.py`(Blueprint) + 应用工厂 `create_app`。

### 14. 什么是依赖注入（DI）？FastAPI 如何体现？
DI 把组件依赖由外部传入而非内部硬编码。FastAPI 用 `Depends(get_db)` 注入 DB Session，便于测试时替换为内存数据库（`conftest.py` 中的 `override_get_db`）。好处：解耦、可测、生命周期可控。

### 15. 应用工厂模式（Flask）的好处？
`create_app()` 在调用时才构建 `app`、初始化扩展、注册蓝图。好处：多实例配置隔离、易于测试（测试中可覆盖 `SQLALCHEMY_DATABASE_URI` 为内存库）、支持蓝图按需挂载。

### 16. REST API 设计要点？
- 资源用名词复数：`/api/orders`、`/api/products`
- 用 HTTP 方法表达动作：GET 查、POST 建、PUT/PATCH 改、DELETE 删
- 状态码语义：201 创建、400 校验失败、404 不存在、401/403 鉴权
- 分页（`PageNumberPagination`）、过滤、版本（`/api/v1`）
- 幂等性：GET/PUT/DELETE 幂等，POST 不幂等（下单需防重复提交）

---

## 四、数据库与 ORM

### 17. ORM 的优缺点？
- 优点：面向对象、跨数据库、防 SQL 注入、开发效率高。
- 缺点：复杂查询性能差、N+1 问题、学习成本。
- 缓解：Eager loading（`selectin`/`prefetch_related`）、原生 SQL、读写分离。

### 18. 什么是 N+1 查询？如何避免？
循环查子表导致 1 次主查询 + N 次子查询。本项目：
- Django：`Order.objects.prefetch_related("items__product")`
- SQLAlchemy：`lazy="selectin"`（订单项预加载）
- 也可用 `selectinload`/`joinedload`。

### 19. 事务与 ACID？
- 原子性：订单与订单项必须同时成功/失败（Django `transaction.atomic`、SQLAlchemy `session.commit` 整体提交）。
- 一致性：总额 = Σ(单价×数量)，应在事务内计算。
- 隔离性：并发下单用行锁/乐观锁防超卖。
- 持久性：提交后落盘。

### 20. 库存超卖如何防止？
- 数据库层面：`UPDATE products SET stock=stock-1 WHERE id=? AND stock>=1`（带条件的原子更新）+ `select_for_update()` 行锁。
- 应用层面：Redis 预扣库存 + 消息队列异步落库。
- 本项目 `stock` 字段仅记录，落地生产应加入扣减逻辑与乐观锁（`version` 字段）。

### 21. 索引与慢查询优化？
- 高频过滤/连接/排序字段建索引（`customer_name`、`status`、`created_at`）。
- 复合索引遵循最左前缀；避免 `SELECT *`、用 `only()`/`values()`。
- 用 `EXPLAIN` 分析执行计划。

---

## 五、架构设计（重点）

### 22. 单体架构 vs 微服务？
- 单体：部署简单、事务一致、调试易；随规模变大耦合重、扩展需整体伸缩。
- 微服务：独立部署/伸缩/技术栈、故障隔离；引入分布式事务、网络延迟、运维复杂（需要网关、服务发现、链路追踪）。
- 选型：早期用模块化单体（如 Django 多 app），业务边界清晰后再拆分订单服务、商品服务。

### 23. 分层架构（本项目体现）
表现层（API/Router）→ 业务层（Service/CURD）→ 数据层（ORM/Model）。
- 好处：关注点分离、可替换实现、易测试。
- 本项目 FastAPI 把 CRUD 单独抽到 `crud.py`，就是经典分层；避免在路由里直接写 SQL。

### 24. 如何设计一个"订单管理系统"的架构演进？
1. **MVP（当前仓库）**：单应用 + SQLite + 同步 API，快速验证。
2. **生产化**：PostgreSQL + Gunicorn 多进程 + Docker + Nginx 反向代理。
3. **拆分服务**：订单服务 / 商品服务 / 用户服务，通过 REST 或 gRPC 通信。
4. **异步化**：下单后发消息到 MQ（Celery/RabbitMQ/Kafka）处理库存扣减、发邮件、生成发票，接口立即返回（削峰填谷）。
5. **高可用**：读写分离、Redis 缓存热点商品、订单分库分表（按用户 ID 哈希）、多副本 + 负载均衡。

### 25. 缓存策略（Redis）
- 读多写少：商品详情、库存缓存；Cache-Aside 模式（先查缓存，未命中查库并回填）。
- 一致性：写时删除/更新缓存（先更新 DB 再删缓存）。
- 防止缓存击穿：热点 key 永不过期或互斥锁；穿透：布隆过滤器/空值缓存；雪崩：过期时间加随机抖动。

### 26. 消息队列的作用与场景？
- 解耦：订单服务不直接调用库存/通知服务。
- 异步：下单后异步处理非核心链路。
- 削峰：秒杀流量先入队，消费者按能力处理。
- 本项目可用 Celery（`django_orders`）做异步任务，FastAPI 配合 `arq`/`Celery`。

### 27. 认证与鉴权？
- 认证（你是谁）：Session-Cookie（Django 自带）、JWT（无状态，适合微服务）、OAuth2（第三方）。
- 鉴权（你能做什么）：RBAC 角色权限。
- FastAPI 内置 `OAuth2PasswordBearer` + `python-jose` 签发 JWT；Django 用 `djangorestframework-simplejwt`。

### 28. 幂等性设计（面试高频）
重复请求（网络重试、用户双击）不应产生副作用：
- 下单：前端禁用 + 后端 token/订单号唯一约束（`UNIQUE`）。
- 支付回调：用流水号做幂等表，已处理直接返回成功。
- HTTP：POST 配 `Idempotency-Key` 头。

### 29. 水平扩展 vs 垂直扩展？
- 垂直：升级单机 CPU/内存，有上限、需停机。
- 水平：加机器 + 负载均衡，近乎无限；要求服务无状态（Session 外置到 Redis）。
- 无状态 API（本项目）天然适合水平扩展。

### 30. API 网关与限流？
- 网关统一鉴权、路由、限流、日志、灰度。
- 限流算法：令牌桶、漏桶。FastAPI 可用 `slowapi`/`redis-cell`；Django 用 `django-ratelimit`。
- 保护下单接口防止刷单。

---

## 六、测试与工程化

### 31. 单元测试、集成测试、端到端测试的区别？
- 单元：测单个函数/类，mock 外部依赖（如 DB），本项目 `tests/` 用内存 SQLite 隔离。
- 集成：测多组件协作（API + DB 真实交互），如本仓库的 `TestClient` 全流程。
- E2E：模拟真实用户（Playwright/Selenium）。

### 32. 本项目的测试隔离是怎么做的？
- FastAPI/Flask：`conftest.py` 用内存 SQLite（`StaticPool` / `:memory:`）+ 依赖覆盖，测试间互不污染。
- Django：`manage.py test` 自动建独立 test 数据库，跑完销毁。

### 33. Mock 与 Fixture？
- `unittest.mock` / `pytest-mock` 替换外部服务（支付网关、短信）。
- Fixture 提供可复用的测试上下文（DB Session、client）。

### 34. CI/CD 与容器化？
- Dockerfile 固化运行环境；`docker-compose` 一键起服务+数据库。
- CI：GitHub Actions 跑 `pytest` + lint（`ruff`/`flake8`）+ 类型检查（`mypy`）。
- CD：构建镜像 → 推仓库 → K8s/云部署。

---

## 七、性能优化清单

### 35. Python 常见性能瓶颈与优化
- 用内置类型/标准库（`collections`、`itertools`）。
- I/O 密集用异步；CPU 密集用多进程或 C 扩展（`numpy`/`cython`）。
- 减少循环内 DB 查询（批量 `bulk_create`、预加载）。
- 用生成器处理大数据；用 `orjson` 加速 JSON 序列化。
- 连接池（SQLAlchemy `pool_size`、Django `CONN_MAX_AGE`，本项目已设 60s）。

### 36. 数据库层面优化
- 加索引、避免 `SELECT *`、分页用游标而非 `OFFSET` 大偏移。
- 读写分离、冷热数据分离、归档历史订单。

---

## 八、高频系统设计实战题

### 37. 设计一个"秒杀/限时抢购"系统
- 前端：按钮置灰、答题/验证码防刷。
- 接入层：限流、黑名单、Nginx。
- 库存：Redis 原子预扣（`DECR`），预扣成功才进入下单队列。
- 异步：MQ 消费落库 + 真正扣减 DB 库存（带行锁）。
- 超时：下单后 15 分钟未支付自动释放库存（`DelayedQueue`/定时任务）。
- 防超卖：DB 扣减带 `stock>=1` 条件兜底。

### 38. 设计一个短链服务
- 发号器（雪花算法/自增 ID）→ Base62 编码。
- 跳转：`301/302` + Redis 缓存映射。
- 统计：异步落库访问日志。

### 39. 如何排查线上慢接口？
1. 看监控/日志定位慢请求与耗时分布。
2. APM（如 `py-spy`/`sentry`）抓火焰图。
3. 检查是否存在 N+1、慢 SQL（`EXPLAIN`）、锁等待。
4. 是否缓存缺失/外部调用超时。
5. 加索引、加缓存、异步化、扩容。

---

## 九、Python 进阶

### 40. `is` 与 `==` 的区别？
- `==` 比较值；`is` 比较对象身份（内存地址）。小整数池（-5~256）和短字符串驻留会导致 `is` 意外为 True，比较值用 `==`。

### 41. 元类（metaclass）与用途？
类的类，控制类的创建（如 Django Model、SQLAlchemy 声明基类 `DeclarativeBase`）。日常业务很少手写，但框架大量使用。

### 42. 描述符（descriptor）？
实现 `__get__/__set__/__delete__` 的对象，是 `@property`、ORM 字段、`DecimalField` 的底层机制。

### 43. 上下文管理器与 `with`？
实现 `__enter__/__exit__`，保证资源释放（文件、连接、事务）。`try/finally` 的语法糖；也常用 `@contextmanager`。

### 44. 内存管理与垃圾回收？
- 引用计数为主，循环引用用分代垃圾回收（gc）兜底。
- 弱引用（`weakref`）避免循环引用；`del` 只减引用。

---

## 十、结合本项目的"面试自我陈述"要点
- **统一数据模型**：Product / Order / OrderItem，下单自动汇总 `total_amount`（在事务内计算）。
- **三种实现对比**：同一需求在不同框架的落地差异，体现对框架本质的理解。
- **架构演进思路**：从单体 SQLite → Docker + PostgreSQL → 服务拆分 + MQ 异步 + Redis 缓存。
- **工程素养**：分层、依赖注入、可测性（内存库隔离）、容器化、DB 切换（环境变量）。
- **待完善项（可主动提及）**：鉴权、库存扣减防超卖、幂等、限流、缓存——展示对生产短板的认知。

> 提示：面试不只背答案，要能就每个点"画出架构图 + 说清取舍 + 结合项目举例"。

---

## 十一、Python 语言进阶补充

### 45. `__new__` 与 `__init__` 的区别？
- `__new__` 是类方法，负责**创建并返回实例**（先调用），常用于单例模式、不可变类型子类化（如 `str`/`tuple` 子类）。
- `__init__` 是实例方法，负责**初始化实例属性**（后调用），无返回值。
- 单例示例：
```python
class Singleton:
    _instance = None
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
```

### 46. `__slots__` 的作用与权衡？
- 默认每个类实例有 `__dict__` 存储属性，内存开销大。`__slots__ = ('name', 'age')` 改用固定槽位，省内存、访问更快。
- 代价：不能再动态添加 `__slots__` 之外的属性；不支持多继承混用；`@property` 仍可用但需注意。
- 适用：大量实例的对象（如 ORM 模型、数据抓取的 DTO）。

### 47. `dataclass` 装饰器？
Python 3.7+ 自动生成 `__init__`/`__repr__`/`__eq__` 等，减少样板代码：
```python
from dataclasses import dataclass, field

@dataclass
class OrderItem:
    product_id: int
    quantity: int = 1
    unit_price: float = 0.0
    tags: list = field(default_factory=list)  # 可变默认值安全写法
```
- `frozen=True` 可实现不可变 dataclass（可哈希、可作 dict key）。
- 与 Pydantic 的区别：`dataclass` 无运行时校验，Pydantic 有类型校验 + 序列化。

### 48. 闭包与作用域（LEGB）？
- 查找顺序：**L**ocal → **E**nclosing → **G**lobal → **B**uilt-in。
- 闭包：内层函数引用外层函数的变量，外层返回后变量仍存活。
- 陷阱：在循环里创建闭包 `lambda` 时 `i` 是延迟绑定的，需用默认参数 `lambda x, i=i: x+i` 固定。
- `nonlocal` 修改外层变量；`global` 修改模块级变量。

### 49. MRO 与多继承？
- Python 用 C3 线性化算法确定方法解析顺序，通过 `Cls.mro()` 查看。
- 经典菱形继承 `D(B, C)`，调用 `super()` 会按 MRO 链依次执行各父类。
- `super()` 并非只调用"父类"，而是按 MRO 调用下一个类——这是多重继承协作式 `super()` 的核心。

### 50. 类型注解与静态类型检查？
- 内置类型注解：`def add(a: int, b: int) -> int: ...`
- `typing` 模块：`Optional[X]`（= `X | None`，3.10+）、`List[int]`、`Dict[str, Any]`、`Callable[[int], str]`。
- `mypy`/`pyright` 做静态检查；`pydantic` 在运行时校验。
- 3.9+ 可直接用 `list[int]` 代替 `List[int]`；3.10+ 可用 `int | str` 代替 `Union[int, str]`。
- 本项目 FastAPI 的 SQLAlchemy 模型用 `Mapped[int]` 注解，Pydantic schema 用 `Field(gt=0)` 约束。

### 51. `collections` 模块高频用法？
- `defaultdict(list)`：自动初始化值，分组聚合。
- `Counter`：计数统计，`most_common(n)` 取 Top-N。
- `OrderedDict`：有序字典（3.7+ 普通 dict 已有序，但 `OrderedDict` 仍用于强调顺序 + `move_to_end` 实现 LRU）。
- `deque`：双端队列，`appendleft`/`popleft` O(1)，适合队列/栈。
- `namedtuple`/`typing.NamedTuple`：轻量不可变记录类型。

### 52. `functools` 常用工具？
- `lru_cache(maxsize=128)`：LRU 缓存，纯函数加速（斐波那契、递归）。
- `partial(func, *args)`：偏函数，固定部分参数。
- `wraps(wrapped)`：装饰器中保留原函数元信息（`__name__`/`__doc__`）。
- `reduce(func, iterable)`：累积归约（需从 `functools` 导入）。
- `singledispatch`：基于第一个参数类型的函数重载。

### 53. 异常处理最佳实践？
- 精确捕获：`except ValueError` 而非裸 `except:`。
- 多异常：`except (ValueError, KeyError) as e`。
- 不要吞异常；需要时 `logging.exception()` 记录堆栈。
- `else` 子句：无异常时执行（分离 try 中的业务逻辑）；`finally` 必执行（资源释放）。
- 自定义异常继承 `Exception` 而非 `BaseException`；可定义层级 `class OrderError(Exception)` → `class StockNotEnough(OrderError)`。
- FastAPI 用全局异常处理器统一返回：
```python
@app.exception_handler(StockNotEnough)
async def handler(req, exc):
    return JSONResponse(status_code=400, content={"detail": str(exc)})
```

### 54. Python 3.8+ ~ 3.12+ 值得知道的新特性？
- **海象运算符 `:=`（3.8）**：赋值并返回值，常用于 `if (n := len(data)) > 10`、循环读取。
- **`match-case`（3.10）**：结构化模式匹配，替代冗长 `if-elif`，支持解构。
```python
match status:
    case "pending" | "paid": ...
    case {"code": int(code)}: ...
```
- **`TypeAlias` / `type` 语句（3.12）**：显式类型别名 `type Vector = list[float]`。
- **泛型新语法（3.12）**：`def func[T](x: T) -> T`，PEP 695。
- **f-string 嵌套（3.12）**：`f"{f'{x=}'}"` 合法。
- **`tomllib`（3.11）**：标准库内置 TOML 解析。

---

## 十二、并发与异步补充

### 55. `concurrent.futures` 的线程池/进程池？
```python
from concurrent.futures import ThreadPoolExecutor, as_completed
with ThreadPoolExecutor(max_workers=10) as pool:
    futures = [pool.submit(fetch_url, url) for url in urls]
    for f in as_completed(futures):
        print(f.result())
```
- `ThreadPoolExecutor` 适合 I/O 密集；`ProcessPoolExecutor` 绕开 GIL 适合 CPU 密集。
- `map(fn, iterable)` 保序返回；`submit` + `as_completed` 完成即返回。
- 注意进程池参数需可 pickle；线程池共享内存注意加锁。

### 56. `asyncio.gather` vs `asyncio.wait` vs `TaskGroup`？
- `gather(*tasks)`：按传入顺序返回结果列表；`return_exceptions=True` 不抛异常。
- `wait(tasks)`：返回 `(done, pending)` 两个集合，需自己取结果，可配合 `FIRST_COMPLETED`。
- `TaskGroup`（3.11+）：结构化并发，任一子任务异常会取消其余，推荐替代裸 `gather`：
```python
async with asyncio.TaskGroup() as tg:
    t1 = tg.create_task(fetch_a())
    t2 = tg.create_task(fetch_b())
# 此处 t1/t2 已完成
```

### 57. 死锁产生的四个必要条件与避免？
互斥、占有并等待、不可剥夺、循环等待。避免：统一锁顺序、设超时（`Lock.acquire(timeout=)`）、用 `with` 自动释放、尽量减小临界区。

### 58. `multiprocessing` 进程间通信方式？
- `Queue` / `Pipe`：传递可 pickle 对象。
- `Manager`：代理共享 `dict`/`list`/`Value`，开销较大但跨进程透明。
- `SharedMemory`（3.8+）：共享内存段，传大数据（如 numpy 数组）零拷贝。
- `Value`/`Array`：C 类型共享变量。

---

## 十三、Web 与网络补充

### 59. WSGI 与 ASGI 的区别？
- **WSGI**（PEP 3333）：同步接口 `app(environ, start_response)`，每个请求一个线程，不适合长连接/WebSocket。Django/Flask 传统模式。
- **ASGI**（异步）：支持 async/await、WebSocket、HTTP2，事件循环驱动。Django 3.0+ / FastAPI / Starlette 基于 ASGI。
- 服务器：WSGI → Gunicorn/uWSGI；ASGI → Uvicorn/Daphne/Hypercorn。
- 本项目 FastAPI 用 Uvicorn（ASGI）；Django/Flask 用 Gunicorn（WSGI，Django 也可配 ASGI）。

### 60. 中间件（Middleware）机制？
- 请求/响应链，洋葱模型：请求自外向内穿过各中间件，响应自内向外返回。
- Django：`MIDDLEWARE` 列表，`__call__` 实现。
- FastAPI：`@app.middleware("http")` 或 Starlette `Middleware` 类。
- Flask：`@app.before_request` / `@app.after_request` 钩子。
- 常见用途：鉴权、CORS、日志、限流、压缩、请求 ID 注入。

### 61. CORS 跨域原理与处理？
- 浏览器同源策略限制跨域 JS 读取响应。简单请求直接发，复杂请求先发 `OPTIONS` 预检。
- 服务端响应头：`Access-Control-Allow-Origin`、`Allow-Methods`、`Allow-Headers`、`Allow-Credentials`、`Max-Age`。
- Django 用 `django-cors-headers`；FastAPI 用 `CORSMiddleware`；Flask 用 `flask-cors`。

### 62. API 版本管理策略？
- URL 版本：`/api/v1/orders`（最直观，本项目可用）。
- Header 版本：`Accept: application/vnd.api+json;version=1`。
- 查询参数：`?version=1`。
- 弃用策略：旧版本返回 `Sunset`/`Deprecation` 头，给迁移窗口。

### 63. REST vs GraphQL vs gRPC？
| 维度 | REST | GraphQL | gRPC |
| --- | --- | --- | --- |
| 风格 | 资源 + HTTP 方法 | 单端点查询语言 | 基于 Protobuf 的 RPC |
| 数据获取 | 固定字段，可能过/欠取 | 客户端声明所需字段 | 强类型二进制，高性能 |
| 适用 | 通用 Web API、CRUD | 复杂前端按需取数 | 微服务内部高性能通信 |
| 生态 | 最广 | 前端友好 | 多语言生成 stub |

---

## 十四、数据库与缓存补充

### 64. 数据库连接池原理？
- 预创建一批连接复用，避免每次 TCP+鉴权握手开销。
- SQLAlchemy `create_engine(pool_size=10, max_overflow=20, pool_pre_ping=True, pool_recycle=3600)`。
- Django `CONN_MAX_AGE`（默认 0 即每请求新建，设为 60s 可复用）。
- 异步驱动 `asyncpg` 内置连接池；`databases`/SQLAlchemy async 也需配置池。
- 生产中池大小 ≈ `(核心数 * 2 + 磁盘数)` 的经验值，需结合 DB `max_connections`。

### 65. SQLAlchemy Session 生命周期与常见陷阱？
- Session 不是线程安全，每个请求/任务应独立 Session（FastAPI 用 `Depends(get_db)` 生成器自动关闭）。
- `expire_on_commit`：提交后实例属性过期，下次访问触发惰性加载，易产生 DetachedInstanceError。
- `session.merge(obj)` 把游离对象重新关联；`session.flush()` 提前发 SQL 但不提交事务。
- 长事务/大批量用 `bulk_save_objects` 或分批 commit 避免内存膨胀。

### 66. 读写分离如何实现？
- 主库写、从库读，主从通过 binlog 同步（最终一致）。
- 应用层：Django `DATABASE_ROUTERS`；SQLAlchemy 多引擎 + `bind` 映射。
- 中间件：ProxySQL、MyCAT、PgBouncer + 独立读副本。
- 注意：写入后立即读取需走主库（可用"读己写"路由或短暂强制主库）。

### 67. Redis 常见数据类型与应用场景？
| 类型 | 场景 |
| --- | --- |
| String | 缓存对象 JSON、计数器（`INCR`）、分布式锁 |
| Hash | 商品属性、用户信息（`HSET`/`HGETALL`） |
| List | 消息队列（`LPUSH`/`BRPOP`）、最新 N 条 |
| Set | 标签、共同关注、去重 |
| ZSet | 排行榜、延迟队列（score=时间戳） |
| Stream | 消息流（5.0+，支持消费者组） |
| Bitmap | 布隆过滤器、用户签到统计 |

### 68. 分布式锁如何实现？
- **Redis SETNX + 过期**：`SET key val NX EX 30`。需注意业务超时——用唯一 value 解锁前校验（Lua 脚本原子）。
- **Redlock**：多节点加锁，多数成功才算成功（Redis 官方推荐但有争议）。
- **Zookeeper/etcd**：基于租约/临时节点，强一致但复杂。
- **数据库锁**：`SELECT ... FOR UPDATE` 行锁；唯一约束幂等。
- 注意：锁一定要设过期 + 续期（看门狗），避免死锁。

### 69. 数据库迁移策略？
- Django Migrations（本项目用）：`makemigrations` + `migrate`，版本化、可回滚。
- Alembic（Flask-Migrate / SQLAlchemy）：`autogenerate` + `upgrade`/`downgrade`。
- 生产原则：小步迁移、避免破坏性变更（先加列后删旧列）、`expand-contract` 模式分两版本上线。
- 大表加列/加索引：MySQL `pt-online-schema-change`、PostgreSQL `CONCURRENTLY` 避免锁表。

---

## 十五、架构补充（分布式高频）

### 70. CAP 理论与 BASE？
- **CAP**：一致性（C）、可用性（A）、分区容错（P）三选二；网络分区不可避免，实际在 CP 与 AP 间取舍。
- CP 系统：Zookeeper、etcd、多数关系数据库（强一致优先）。
- AP 系统：Eureka、Cassandra、DynamoDB（可用性优先，最终一致）。
- **BASE**：基本可用、软状态、最终一致——AP 系统的实践准则。
- 电商下单：库存强一致（CP），订单详情/评论可最终一致（AP）。

### 71. 服务注册与发现？
- 服务实例动态扩缩容时需自动感知地址。组件：Consul、Nacos、Eureka、etcd + 自研。
- 客户端发现：消费者直接查注册中心缓存列表，自己负载均衡。
- 服务端发现：经过网关/代理转发。
- 健康检查：心跳/TCP/HTTP 探针；不健康实例摘除。

### 72. 熔断器（Circuit Breaker）？
- 防止级联故障：下游异常率超阈值时熔断，直接快速失败一段时间，避免雪崩。
- 三态：Closed（正常）→ Open（熔断，快速失败）→ Half-Open（试探放行少量请求）。
- 库：`pybreaker`、`circuitbreaker`；Go 生态 `Hystrix`/`sentinel`。
- 常配合重试、限流、降级使用。

### 73. 分布式追踪（Distributed Tracing）？
- 一次请求跨多服务，用 traceId 串联 spans，可视化调用链与耗时。
- 标准：OpenTelemetry（合并 OpenTracing + OpenCensus）。
- 实现：Jaeger、Zipkin、SkyWalking、Tempo。
- Python 接入：`opentelemetry-instrumentation-fastapi`/`django`/`flask` 自动埋点。

### 74. CQRS 与 Event Sourcing？
- **CQRS**：读写模型分离，写用命令模型（强一致），读用查询模型（可反范式/读副本）。
- **Event Sourcing**：只追加事件日志，当前状态由事件回放得到，天然审计 + 可回溯。
- 适用：复杂领域、审计要求高、读写比例悬殊（如订单、账务）。
- 代价：复杂度大幅上升，最终一致、需快照优化回放。

### 75. DDD（领域驱动设计）核心概念？
- 战略：限界上下文（Bounded Context）、上下文映射、子域（核心/支撑/通用）。
- 战术：实体（有身份）、值对象（无身份，如金额）、聚合（一致性边界）、聚合根、领域事件、仓储（Repository）。
- 应用：把业务语言（统一语言 Ubiquitous Language）直接映射代码；避免贫血模型，把行为放进领域对象。
- 本项目可演进：Order 作为聚合根，OrderItem 只能通过 Order 添加，保证业务不变量。

---

## 十六、安全专题

### 76. SQL 注入如何防护？
- 永远用参数化查询 / ORM 绑定：`cursor.execute("WHERE id=%s", (id,))`。
- 禁止字符串拼接 SQL（即使拼接用户输入做"排序字段"也危险，应白名单校验列名）。
- ORM 默认参数化；但 `raw()`/`text()` 仍需注意。最小权限账户 + WAF 兜底。

### 77. XSS 与 CSRF？
- **XSS**（跨站脚本）：注入恶意 JS。防护：输出转义、CSP 头、`HttpOnly` Cookie、框架自动转义（Jinja2/Django 模板默认转义）。
- **CSRF**（跨站请求伪造）：借用户已登录 Cookie 发请求。防护：CSRF Token（Django 默认）、`SameSite` Cookie、敏感操作二次验证。
- 本项目 Django 默认开启 `CsrfViewMiddleware`；API 场景用 JWT（无 Cookie）可豁免。

### 78. 密码存储与哈希？
- 永远不要明文/可逆加密存储密码。用**慢哈希 + 盐**：`bcrypt`/`argon2`/`pbkdf2`。
- Django `make_password` / `check_password`（默认 PBKDF2，可换 bcrypt）；Passlib 库通用。
- 验证：用 `secrets.compare_digest` 防时序攻击。

### 79. OWASP Top 10 概览？
注入、失效认证、敏感数据泄露、XML 外部实体（XXE）、失效访问控制、安全配置错误、XSS、不安全反序列化、使用含已知漏洞组件、日志与监控不足。新版本（2021）调整为：访问控制失效、加密失败、注入、不安全设计、安全配置错误、易受攻击组件、身份认证失败、软件与数据完整性失败、日志与监控不足、SSRF。

### 80. JWT 原理与使用注意？
- Header（算法）+ Payload（claims）+ Signature，Base64 拼接后用密钥签名，无状态。
- 优点：去中心化、易跨域、适合微服务。
- 缺点：无法主动吊销（需黑名单/短时效 + refresh token）、Payload 默认不加密（别放敏感数据）、密钥泄露风险。
- 实践：access token 短（15min）+ refresh token 长（7d）；`HS256` 对称或 `RS256` 非对称签名；本项目可加 `OAuth2PasswordBearer`。

---

## 十七、部署与运维

### 81. Gunicorn worker 模型？
- Pre-fork 模型：主进程预先 fork N 个 worker，每个 worker 独立处理请求。
- worker 类型：`sync`（默认，一请求一线程）、`gevent`/`eventlet`（协程）、`uvicorn.workers.UvicornWorker`（跑 ASGI）。
- worker 数经验值：`(2 * CPU 核心数 + 1)`；I/O 密集可上调。
- `-k gevent -w 4 --threads` 组合；`--max-requests` 防内存泄漏定期重启 worker。

### 82. Nginx 反向代理的作用？
- 负载均衡、SSL 终止、静态资源加速、限流、缓存、请求头注入。
- 典型：`Nginx:443 → Gunicorn:8000`，`proxy_set_header Host/Real-IP`。
- upstream 配置多后端做轮询/加权/IP hash；健康检查被动摘除。

### 83. 蓝绿部署 / 金丝雀发布 / 滚动发布？
- **蓝绿**：两套环境切换，秒级回滚但需双倍资源。
- **金丝雀**：小流量灰度新版本，逐步放量，可快速回退。
- **滚动**：逐个实例替换，资源占用平滑但回滚慢。
- K8s `Deployment` 默认滚动，配合 `Service` + Istio/Argo Rollouts 做金丝雀。

### 84. 可观测性三支柱？
- **Metrics**：Prometheus + Grafana，指标（QPS、延迟、错误率）。
- **Logs**：ELK/Loki，结构化日志，关联 traceId。
- **Traces**：Jaeger/Tempo，跨服务调用链。
- Python：`prometheus-client`、`structlog`/`logging`、`opentelemetry`；告警用 Alertmanager。

---

## 十八、测试补充

### 85. pytest fixture 的 scope？
- `function`（默认）：每个测试函数前后；`class`：每个类一次；`module`：每个文件一次；`session`：整个会话一次。
- 越外层 scope 复用越多但隔离性差；DB session 通常用 `function` 隔离，昂贵的应用实例用 `session`。
- `autouse=True` 自动应用；`params` 参数化 fixture 生成多组数据。

### 86. 覆盖率测试？
- `pytest-cov`：`pytest --cov=app --cov-report=html`。
- 目标行覆盖 80%+，但分支覆盖更严格；100% 覆盖不代表正确，需配合有意义的断言。
- CI 中卡阈值，低于阈值失败。

### 87. 性能测试与压测工具？
- **Locust**（Python）：用代码定义用户行为，分布式压测，Web UI 实时看 QPS/延迟。
- **wrk**/**ab**：轻量命令行压测。
- 关注：QPS、P50/P95/P99 延迟、错误率、资源瓶颈（CPU/内存/DB 连接）。
- 压测前先确认环境隔离，避免打挂生产。

### 88. Property-Based Testing（基于属性的测试）？
- `hypothesis` 库：声明性质而非具体输入，框架自动生成大量随机用例。
```python
from hypothesis import given, strategies as st

@given(st.lists(st.integers(min_value=0)))
def test_sort_idempotent(xs):
    assert sorted(sorted(xs)) == sorted(xs)
```
- 适合算法、序列化/反序列化、边界条件发现。

---

## 十九、数据结构与算法（手撕高频）

### 89. LRU 缓存实现？
```python
from collections import OrderedDict

class LRUCache:
    def __init__(self, capacity: int):
        self.cap = capacity
        self.od = OrderedDict()
    def get(self, key):
        if key not in self.od: return -1
        self.od.move_to_end(key)  # 移到末尾=最近使用
        return self.od[key]
    def put(self, key, value):
        if key in self.od:
            self.od.move_to_end(key)
        self.od[key] = value
        if len(self.od) > self.cap:
            self.od.popitem(last=False)  # 弹出最久未用
```
进阶：用双向链表 + dict 手写（面试常考）。

### 90. Top-K 问题？
- 小顶堆维护 K 个最大：`heapq.nlargest(k, iterable)`，O(N log K)。
- 大数据流场景用大小为 K 的堆；不可全量排序。

### 91. 大文件 / 流式数据处理？
- 行读取避免全量加载：`for line in open(file)`（迭代器）。
- 外部排序：分块排序写临时文件 → 多路归并（`heapq.merge`）。
- 生成器 + `yield` 流式转换；`csv` 模块逐行处理。
- 本项目订单导出 CSV 应流式生成，避免大结果集 OOM。

### 92. 常见算法复杂度速记？
| 结构/算法 | 平均 | 最坏 |
| --- | --- | --- |
| 数组查找 | O(n) | O(n) |
| 二分查找 | O(log n) | O(log n) |
| 哈希表查找 | O(1) | O(n) |
| 平衡树（AVL/红黑） | O(log n) | O(log n) |
| 快排 | O(n log n) | O(n²) |
| 归并排序 | O(n log n) | O(n log n) |
| 堆排序 | O(n log n) | O(n log n) |

---

## 二十、行为面试与软技能（加分项）

### 93. 常见 STAR 行为题准备
- **S**ituation（背景）→ **T**ask（任务）→ **A**ction（行动）→ **R**esult（结果）。
- 准备 3~5 个故事：一次性能优化、一次线上故障排查、一次技术选型、一次跨团队协作冲突、一次推动重构。
- 结果尽量量化：QPS 提升 X%、延迟下降 Yms、故障恢复缩短到 Z 分钟。

### 94. "你做过最有挑战的项目？"怎么答？
- 用本项目举例：同一业务三框架实现，体现对框架本质与架构演进的理解。
- 强调取舍：Django 全栈快交付 vs FastAPI 高性能 API vs Flask 灵活可控。
- 落到细节：N+1 优化（prefetch/selectin）、事务原子性、测试隔离（依赖覆盖/内存库）、Docker 化部署。
- 延伸生产化思考：加鉴权、Redis 缓存、MQ 异步、限流、监控——展示"知道离生产还差什么"。

### 95. 反向提问（面试官问你有什么问题）？
- 团队技术栈与近期技术演进方向。
- 代码评审、CI/CD、测试覆盖的现状与目标。
- 业务核心指标、团队在做的高优先级项目。
- 个人成长路径与 mentor 机制。
- 避免只问薪资福利（留到 HR 环节）。

---

## 二十一、设计模式（Python 视角）

### 96. 常见设计模式速览
- **单例**：模块天然单例，或 `__new__` / 元类 /装饰器实现。
- **工厂**：`dict` 映射类名→类，或 `__init_subclass__` 注册。
- **策略**：把算法注入为可调用属性，或 `functools.singledispatch`。
- **观察者**：信号库（Django signals、Blinker）或手写回调列表。
- **模板方法**：基类定义骨架，子类 override 钩子。
- **装饰器**：Python 原生支持，事务/缓存/鉴权最常用。
- **迭代器/生成器**：`__iter__`/`yield`。
- **上下文管理器**：`with` + `__enter__`/`__exit__` 或 `@contextmanager`。
- **依赖注入**：FastAPI `Depends`；或手写容器（`injector` 库）。

### 97. 设计模式的"反模式"与 Pythonic 取舍
- 过度设计：简单 CRUD 不需要 23 种模式全上。
- Python 鸭子类型使得"接口/抽象类"不必像 Java 那样严格。
- 优先用内置机制（装饰器、`dataclass`、`abc.ABC`）而非手写复杂类层级。
- "简单胜于复杂"，但复杂业务需DDD/分层时不要偷懒。

---

## 二十二、Git 与协作

### 98. Git 高频操作？
- `git rebase -i HEAD~3`：交互式压缩最近 3 个提交。
- `git stash` / `git stash pop`：暂存工作区。
- `git cherry-pick <sha>`：把别处提交搬到当前分支。
- `git reflog`：找回误删分支/重置前的状态。
- `git bisect`：二分定位引入 bug 的提交。

### 99. 分支模型（Git Flow / GitHub Flow / Trunk-Based）？
- **Git Flow**：master/develop/feature/release/hotfix，适合版本发布型产品。
- **GitHub Flow**：main + feature 分支 + PR，简单适合持续部署。
- **Trunk-Based**：大家都提交到 main（短分支 + feature flag），适合高频发布、CI 成熟团队。

### 100. 代码评审要点？
- 正确性、边界条件、可读性、命名、重复代码。
- 安全（注入、权限）、性能（N+1、循环内查库）、错误处理。
- 测试是否覆盖关键路径；是否有过度设计。
- 对事不对人，给具体建议而非泛泛"重写一下"。

---

## 二十三、实战编码常考点

### 101. 实现一个线程安全的单例配置加载器
```python
import threading, json
class Config:
    _instance = None
    _lock = threading.Lock()
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:  # 双重检查
                    cls._instance = super().__new__(cls)
                    cls._instance._load()
        return cls._instance
    def _load(self):
        with open("config.json") as f:
            self.data = json.load(f)
```

### 102. 实现一个简易装饰器：重试 + 指数退避
```python
import time, functools, random
def retry(max_retries=3, base_delay=1):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return fn(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise
                    delay = base_delay * (2 ** attempt) + random.random()
                    time.sleep(delay)
        return wrapper
    return deco
```

### 103. 用 `asyncio` 并发请求多个 URL 并限制并发数
```python
import asyncio, aiohttp
async def fetch(sem, session, url):
    async with sem:
        async with session.get(url) as resp:
            return await resp.text()
async def main(urls, concurrency=10):
    sem = asyncio.Semaphore(concurrency)
    async with aiohttp.ClientSession() as session:
        return await asyncio.gather(*[fetch(sem, session, u) for u in urls])
```

### 104. 实现一个简易发布订阅（观察者）
```python
class EventBus:
    def __init__(self):
        self._subs = {}
    def subscribe(self, event, handler):
        self._subs.setdefault(event, []).append(handler)
    def publish(self, event, *args, **kwargs):
        for h in self._subs.get(event, []):
            h(*args, **kwargs)
```

---

## 附录：面试准备清单（自查表）

- [ ] 能讲清 GIL、asyncio 事件循环、多进程/多线程/协程选型
- [ ] 手写装饰器、生成器、上下文管理器、单例
- [ ] 说出 N+1 成因与三种框架的预加载写法
- [ ] 画订单系统从单体到微服务的架构演进图
- [ ] 解释 ACID、隔离级别、行锁/乐观锁防超卖
- [ ] Redis 缓存三大问题（穿透/击穿/雪崩）与应对
- [ ] JWT 流程、CSRF/XSS 防护、密码哈希
- [ ] 本项目三框架的分层差异、测试隔离方案、Docker 部署
- [ ] CAP/BASE、熔断/限流/降级、可观测性三支柱
- [ ] STAR 故事：一次优化、一次故障、一次选型
