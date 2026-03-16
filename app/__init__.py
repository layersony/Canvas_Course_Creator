from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_session import Session

db = SQLAlchemy()
migrate = Migrate()


def create_app():
    app = Flask(__name__)
    app.config.from_object("config.Config")
    app.config["SESSION_TYPE"] = "filesystem"

    db.init_app(app)
    migrate.init_app(app, db)
    Session(app)

    from app.routes import main
    app.register_blueprint(main)

    return app
