from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Product",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200, verbose_name="商品名称")),
                ("price", models.DecimalField(decimal_places=2, max_digits=10, verbose_name="单价")),
                ("stock", models.PositiveIntegerField(default=0, verbose_name="库存")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="创建时间")),
            ],
            options={"verbose_name": "商品", "verbose_name_plural": "商品", "ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="Order",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("customer_name", models.CharField(max_length=100, verbose_name="客户姓名")),
                ("customer_email", models.EmailField(max_length=254, verbose_name="客户邮箱")),
                ("status", models.CharField(choices=[("pending", "待支付"), ("paid", "已支付"), ("shipped", "已发货"), ("completed", "已完成"), ("cancelled", "已取消")], default="pending", max_length=20, verbose_name="状态")),
                ("total_amount", models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name="总金额")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="创建时间")),
            ],
            options={"verbose_name": "订单", "verbose_name_plural": "订单", "ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="OrderItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("quantity", models.PositiveIntegerField(default=1, verbose_name="数量")),
                ("unit_price", models.DecimalField(decimal_places=2, max_digits=10, verbose_name="单价(下单时)")),
                ("order", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="orders.order", verbose_name="订单")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="order_items", to="orders.product", verbose_name="商品")),
            ],
            options={"verbose_name": "订单项", "verbose_name_plural": "订单项"},
        ),
    ]
