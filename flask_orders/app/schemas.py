"""Marshmallow schemas for serialization/validation."""
from marshmallow import EXCLUDE, Schema, fields, validate


class ProductSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    id = fields.Int(dump_only=True)
    name = fields.Str(required=True, validate=validate.Length(max=200))
    price = fields.Float(required=True, validate=validate.Range(min=0))
    stock = fields.Int(load_default=0, validate=validate.Range(min=0))
    created_at = fields.DateTime(dump_only=True)


class ProductUpdateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    name = fields.Str(validate=validate.Length(max=200))
    price = fields.Float(validate=validate.Range(min=0))
    stock = fields.Int(validate=validate.Range(min=0))


class OrderItemInputSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    product_id = fields.Int(required=True)
    quantity = fields.Int(load_default=1, validate=validate.Range(min=1))


class OrderItemSchema(Schema):
    id = fields.Int(dump_only=True)
    product_id = fields.Int(dump_only=True)
    product_name = fields.Str(dump_only=True)
    quantity = fields.Int(dump_only=True)
    unit_price = fields.Float(dump_only=True)
    subtotal = fields.Float(dump_only=True)


class OrderSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    id = fields.Int(dump_only=True)
    customer_name = fields.Str(required=True, validate=validate.Length(max=100))
    customer_email = fields.Email(required=True)
    status = fields.Str(load_default="pending")
    total_amount = fields.Float(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    items = fields.List(fields.Nested(OrderItemInputSchema), load_default=list)


class OrderUpdateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    status = fields.Str(required=True)


product_schema = ProductSchema()
product_list_schema = ProductSchema(many=True)
product_update_schema = ProductUpdateSchema()
order_schema = OrderSchema()
order_list_schema = OrderSchema(many=True)
order_item_input_schema = OrderItemInputSchema()
order_update_schema = OrderUpdateSchema()
