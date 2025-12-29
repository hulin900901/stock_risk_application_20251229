#!/usr/bin/env python
"""
Django API 服务快速启动脚本
使用简化配置，无需数据库配置
"""
import os
import sys
from pathlib import Path

# 添加项目路径到sys.path
project_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(project_dir))
sys.path.insert(0, str(project_dir / 'src'))

# 使用简化配置
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_app.settings_simple')

def main():
    """启动Django开发服务器"""
    print("=" * 70)
    print("股票量化交易系统 - API 服务")
    print("=" * 70)
    print()
    print("正在启动 Django API 服务...")
    print()
    
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        print("❌ 无法导入Django")
        print("   请先安装: pip install django djangorestframework django-cors-headers")
        sys.exit(1)
    
    # 检查是否需要迁移数据库
    print("1. 检查数据库...")
    try:
        execute_from_command_line(['manage.py', 'migrate', '--noinput'])
        print("   ✅ 数据库准备就绪")
    except Exception as e:
        print(f"   ⚠️ 数据库迁移失败: {e}")
        print("   继续启动服务...")
    
    print()
    print("2. 启动服务器...")
    print()
    print("=" * 70)
    print("服务器地址:")
    print("  http://localhost:8000")
    print()
    print("API文档:")
    print("  http://localhost:8000/api/")
    print()
    print("按 Ctrl+C 停止服务器")
    print("=" * 70)
    print()
    
    # 启动服务器
    execute_from_command_line(['manage.py', 'runserver', '0.0.0.0:8000'])


if __name__ == '__main__':
    main()
