"""Application factory."""
from flask import Flask

from .config import Config


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    # extensions
    from .extensions import db, migrate

    db.init_app(app)
    migrate.init_app(app, db)

    # blueprints
    from .routes import api_bp

    app.register_blueprint(api_bp)

    @app.get("/health")
    def health():
        return {"status": "ok", "app": "Flask 订单管理系统"}

    return app
