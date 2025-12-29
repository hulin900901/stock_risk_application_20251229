from django.apps import AppConfig
import sys
import os

class WebConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'django_app.web'
    
    def ready(self):
        """应用启动时初始化"""
        # 导入信号（必须在应用启动时加载）
        import django_app.web.signals
        
        # 添加项目根目录到 Python 路径
        # django_app/web/apps.py -> django_app/web -> django_app -> parent (project root)
        current_file = os.path.abspath(__file__)
        web_dir = os.path.dirname(current_file)
        django_app_dir = os.path.dirname(web_dir)
        project_root = os.path.dirname(django_app_dir)
        
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
        
        try:
            from src.scheduler.data_scheduler import data_scheduler
            import logging
            
            logger = logging.getLogger(__name__)
            
            # 启动调度器
            data_scheduler.start()
            logger.info("数据调度器已在 Django 应用中启动")
            
            # 添加默认任务（可从配置文件读取）
            # 注意：在开发环境可能不需要启用所有任务
            # data_scheduler.add_daily_update_job(hour=17, minute=30)
            # data_scheduler.add_realtime_monitor_job(interval_minutes=5)
            # data_scheduler.add_weekly_sync_job(day_of_week='sun', hour=2)
            
            logger.info("定时任务配置完成（默认未启用，请在数据管理页面配置）")
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"初始化数据调度器失败: {e}")
