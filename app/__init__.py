from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = 'auth.login'
    login_manager.login_message = '请先登录以访问此页面。'

    from app.routes.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint)

    from app.routes.main import main as main_blueprint
    app.register_blueprint(main_blueprint)

    from app.routes.inventory import inventory as inventory_blueprint
    app.register_blueprint(inventory_blueprint)

    from app.routes.budget import budget as budget_blueprint
    app.register_blueprint(budget_blueprint)

    from app.routes.audit import audit as audit_blueprint
    app.register_blueprint(audit_blueprint)

    from app.routes.maintenance import maintenance as maintenance_blueprint
    app.register_blueprint(maintenance_blueprint)

    from app.routes.notification import notification as notification_blueprint
    app.register_blueprint(notification_blueprint)

    return app
