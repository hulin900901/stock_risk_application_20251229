from django.db.models.signals import post_save
from django.contrib.auth.models import User
from django.dispatch import receiver
from django.db import connection
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def sync_user_to_quant_table(sender, instance, created, **kwargs):
    """Django 用户创建/更新时自动同步到 users 表"""
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO users (id, username, email, password_hash, created_at, updated_at)
                VALUES (%s, %s, %s, 'django_auth', NOW(), NOW())
                ON DUPLICATE KEY UPDATE 
                    username = VALUES(username),
                    email = VALUES(email),
                    updated_at = NOW()
            """, [instance.id, instance.username, instance.email])
            
            action = "创建" if created else "更新"
            logger.info(f"用户同步成功: {action} {instance.username} (ID: {instance.id})")
    except Exception as e:
        logger.error(f"用户同步失败: {instance.username} (ID: {instance.id}) - {e}")
