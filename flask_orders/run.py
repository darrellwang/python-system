"""Development entrypoint."""
import click
from flask.cli import FlaskGroup

from app import create_app
from app.extensions import db

app = create_app()


@app.cli.command("init-db")
def init_db():
    """Create all tables (fallback when not using Flask-Migrate)."""
    with app.app_context():
        db.create_all()
    click.echo("Database tables created.")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
