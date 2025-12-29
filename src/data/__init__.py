"""
数据获取模块
提供Tushare、AkShare数据源的统一访问接口
"""

# 可选导入 - 避免导入错误
try:
    from .tushare_client import TushareClient, tushare_client
except ImportError:
    TushareClient = None
    tushare_client = None

try:
    from .akshare_client import AkShareClient, akshare_client
except ImportError:
    AkShareClient = None
    akshare_client = None

try:
    from .data_manager import DataManager, data_manager
except ImportError:
    DataManager = None
    data_manager = None

__all__ = [
    'TushareClient', 'tushare_client',
    'AkShareClient', 'akshare_client',
    'DataManager', 'data_manager'
]
