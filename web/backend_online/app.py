"""
Siloxane RAG Online Backend
基于 DeepSeek API + 本地 ChromaDB 的在线 RAG 问答系统
"""
import os
import sys
import logging

if sys.platform == 'win32':
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    os.environ['PYTHONUTF8'] = '1'
    os.environ['NO_COLOR'] = '1'

from flask import Flask
from flask_cors import CORS
from config import config, PROJECT_ROOT
from routes import register_blueprints

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_app():
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "web" / "frontend" / "templates"),
        static_folder=str(PROJECT_ROOT / "web" / "frontend" / "static"),
    )
    app.config['SECRET_KEY'] = config.SECRET_KEY

    # 启用 CORS，允许前端跨域访问
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    register_blueprints(app)
    logger.info("Online backend Flask 应用创建完成")
    return app


if __name__ == '__main__':
    # 启动时检查 API Key
    if not config.DEEPSEEK_API_KEY:
        logger.warning("⚠ DEEPSEEK_API_KEY 未设置！请在环境变量中配置")
        logger.warning("   set DEEPSEEK_API_KEY=your_api_key_here")

    print("=" * 80)
    print("Siloxane RAG Online Backend (DeepSeek API)")
    print("=" * 80)
    print(f"\n启动服务器...")
    print(f"API 地址: http://localhost:{config.PORT}")
    print(f"模型: {config.GEN_MODEL}")
    print(f"向量库: {config.COLLECTION_NAME}")
    print(f"\n按 Ctrl+C 停止服务器\n")

    app = create_app()
    app.run(debug=config.DEBUG, host=config.HOST, port=config.PORT)
