from .main import main_bp
from .works import works_bp
from .reader import reader_bp
from .shop import shop_bp
from .admin import admin_bp


def register_blueprints(app):
  app.register_blueprint(main_bp)
  app.register_blueprint(works_bp)
  app.register_blueprint(reader_bp)
  app.register_blueprint(shop_bp)
  app.register_blueprint(admin_bp)


