"""Django settings for stock trading system.

说明:
- `settings_simple.py` 用于快速启动（SQLite，无外部依赖）
- 本文件尽量保持“开箱即用”：优先读取环境变量，其次使用合理默认值
"""

from __future__ import annotations

import os
from pathlib import Path

# Load .env if present (do not print)
try:
    from dotenv import load_dotenv

    _BASE_DIR = Path(__file__).resolve().parent.parent
    load_dotenv(_BASE_DIR / '.env', override=False)
except Exception:
    _BASE_DIR = Path(__file__).resolve().parent.parent

BASE_DIR = _BASE_DIR

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY') or 'django-insecure-dev-key-change-in-production'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DJANGO_DEBUG', 'true').lower() == 'true'

_allowed_hosts = os.getenv('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1')
ALLOWED_HOSTS = [h.strip() for h in _allowed_hosts.split(',') if h.strip()]

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'corsheaders',
    'django_app.web',  # 前端应用
]

# Optional dependency: django-filter
_HAS_DJANGO_FILTERS = False
try:
    import django_filters  # noqa: F401

    INSTALLED_APPS.append('django_filters')
    _HAS_DJANGO_FILTERS = True
except Exception:
    _HAS_DJANGO_FILTERS = False

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'django_app.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'django_app.wsgi.application'

# Database
# - If MySQL credentials are present, use MySQL.
# - Otherwise, fall back to SQLite (same as settings_simple).
MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD', '').strip()
MYSQL_HOST = os.getenv('MYSQL_HOST', 'localhost')
MYSQL_PORT = int(os.getenv('MYSQL_PORT', '3306'))
MYSQL_USER = os.getenv('MYSQL_USER', 'root')
MYSQL_DATABASE = os.getenv('MYSQL_DATABASE', 'quant_trading')

_USE_MYSQL = bool(MYSQL_PASSWORD) and ('YOUR_' not in MYSQL_PASSWORD.upper())

if _USE_MYSQL:
    # Allow using PyMySQL when mysqlclient is not installed
    try:
        import pymysql

        pymysql.install_as_MySQLdb()
    except Exception:
        pass

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': MYSQL_DATABASE,
            'USER': MYSQL_USER,
            'PASSWORD': MYSQL_PASSWORD,
            'HOST': MYSQL_HOST,
            'PORT': MYSQL_PORT,
            'OPTIONS': {
                'charset': 'utf8mb4',
            },
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = os.getenv('DJANGO_TIME_ZONE', 'Asia/Shanghai')
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Login URL
LOGIN_URL = '/web/login/'
LOGIN_REDIRECT_URL = '/web/'

# REST Framework
_DEFAULT_FILTER_BACKENDS = [
    'rest_framework.filters.SearchFilter',
    'rest_framework.filters.OrderingFilter',
]
if _HAS_DJANGO_FILTERS:
    _DEFAULT_FILTER_BACKENDS.insert(0, 'django_filters.rest_framework.DjangoFilterBackend')

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': int(os.getenv('API_PAGE_SIZE', '20')),
    'DEFAULT_FILTER_BACKENDS': _DEFAULT_FILTER_BACKENDS,
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
}

# CORS
CORS_ALLOW_ALL_ORIGINS = os.getenv('CORS_ALLOW_ALL_ORIGINS', 'true').lower() == 'true'
CORS_ALLOW_CREDENTIALS = True

# Logging (console only by default)
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
    },
}

# Login/Logout redirects
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'
# Use Redis if configured; otherwise fall back to local memory cache.
REDIS_HOST = os.getenv('REDIS_HOST', '').strip()
REDIS_PORT = os.getenv('REDIS_PORT', '').strip()
REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', '').strip()

# 启用Redis缓存
_USE_REDIS = bool(REDIS_HOST and REDIS_PORT)

if _USE_REDIS:
    # Redis连接配置 - 如果Redis无密码则不使用密码
    # 先尝试无密码连接，如果失败则fallback到本地缓存
    try:
        _redis_location = f"redis://{REDIS_HOST}:{int(REDIS_PORT)}/1"
        CACHES = {
            'default': {
                'BACKEND': 'django.core.cache.backends.redis.RedisCache',
                'LOCATION': _redis_location,
            }
        }
        SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
        SESSION_CACHE_ALIAS = 'default'
    except Exception as e:
        print(f"Redis连接失败，使用本地缓存: {e}")
        _USE_REDIS = False
        CACHES = {
            'default': {
                'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            }
        }
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        }
    }
