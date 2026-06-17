"""
Siloxane RAG Web Application
基于 Flask + Ollama + Chroma 的硅氧烷文献检索问答系统

重构版本 - 模块化架构
"""
import os
import sys
import logging

# Windows 终端编码设置
if sys.platform == 'win32':
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    os.environ['PYTHONUTF8'] = '1'
    # 禁用 ANSI 颜色代码
    os.environ['NO_COLOR'] = '1'

from flask import Flask
from config import config, PROJECT_ROOT
from routes import main_bp, api_bp

# ==================== 日志配置 ====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_app():
    """
    创建 Flask 应用工厂
    
    Returns:
        Flask: 配置完成的 Flask 应用实例
    """
    # 创建 Flask 应用
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "web" / "frontend" / "templates"),
        static_folder=str(PROJECT_ROOT / "web" / "frontend" / "static")
    )
    
    # 配置密钥
    app.config['SECRET_KEY'] = config.SECRET_KEY
    
    # 注册蓝图
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)
    
    logger.info("Flask 应用创建完成")
    
    return app


# ==================== 应用入口 ====================
if __name__ == '__main__':
    print("="*80)
    print("Siloxane RAG Web Application")
    print("="*80)
    print("\n启动服务器...")
    print(f"访问地址: http://localhost:{config.PORT}")
    print(f"局域网访问: http://<你的IP>:{config.PORT}")
    print("\n按 Ctrl+C 停止服务器\n")
    
    # 创建应用
    app = create_app()
    
    # 运行服务器
    app.run(
        debug=config.DEBUG,
        host=config.HOST,
        port=config.PORT
    )
