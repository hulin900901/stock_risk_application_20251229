from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.db import connection


class Command(BaseCommand):
    help = '同步 Django 用户到 users 表'
    
    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            # 获取所有 Django 用户
            django_users = User.objects.all()
            
            synced_count = 0
            for user in django_users:
                # 插入或更新 users 表（密码使用Django auth管理，这里设置占位符）
                cursor.execute("""
                    INSERT INTO users (id, username, email, password_hash, created_at, updated_at)
                    VALUES (%s, %s, %s, 'django_auth', NOW(), NOW())
                    ON DUPLICATE KEY UPDATE 
                        username = VALUES(username),
                        email = VALUES(email),
                        updated_at = NOW()
                """, [user.id, user.username, user.email])
                synced_count += 1
                self.stdout.write(f'同步用户: {user.username} (ID: {user.id})')
            
            self.stdout.write(self.style.SUCCESS(f'✓ 成功同步 {synced_count} 个用户'))
