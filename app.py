
import os
import logging

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix


# Environment configuration
IS_PRODUCTION = os.getenv("FLASK_ENV") == "production"

logging.basicConfig(
    level=logging.INFO if IS_PRODUCTION else logging.DEBUG
)


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)


def create_app():
    app = Flask(__name__)

    # Secret key
    secret_key = os.getenv("SESSION_SECRET")

    if not secret_key:
        if IS_PRODUCTION:
            raise RuntimeError(
                "SESSION_SECRET must be configured in production"
            )

        secret_key = os.urandom(32).hex()

    app.secret_key = secret_key

    # Proxy configuration
    if IS_PRODUCTION:
        app.wsgi_app = ProxyFix(
            app.wsgi_app,
            x_proto=1,
            x_host=1
        )

    # Database configuration
    database_url = os.getenv(
        "DATABASE_URL",
        "sqlite:///portfolio.db"
    )

    # Compatibility with postgres URLs from some hosting providers
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://",
            "postgresql://",
            1
        )

    app.config["SQLALCHEMY_DATABASE_URI"] = database_url

    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "pool_pre_ping": True,
    }

    # Upload and static file configuration
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = (
        31536000 if IS_PRODUCTION else 0
    )

    app.config["TEMPLATES_AUTO_RELOAD"] = not IS_PRODUCTION

    # Session security
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=IS_PRODUCTION,
        SESSION_COOKIE_SAMESITE="Lax"
    )

    # CORS
    allowed_origins = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:3000"
    ).split(",")

    CORS(
        app,
        resources={
            r"/*": {
                "origins": allowed_origins,
                "methods": [
                    "GET",
                    "POST",
                    "PUT",
                    "DELETE",
                    "OPTIONS"
                ],
                "allow_headers": [
                    "Content-Type",
                    "Authorization"
                ]
            }
        }
    )

    # Initialize extensions
    db.init_app(app)

    with app.app_context():
        import models
        import routes

        if not IS_PRODUCTION:
            db.create_all()

            if not models.Project.query.first():
                models.init_sample_data()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000)),
        debug=not IS_PRODUCTION
    )
