# web/backend/routes/__init__.py
"""路由模块"""
from .main_routes import bp as main_bp
from .api_routes import bp as api_bp

__all__ = ['main_bp', 'api_bp']