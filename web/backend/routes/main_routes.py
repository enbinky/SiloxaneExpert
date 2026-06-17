# web/backend/routes/main_routes.py
"""
主页面路由模块
"""
from flask import Blueprint, render_template

bp = Blueprint('main', __name__)


@bp.route('/')
def index():
    """主页"""
    return render_template('index.html')