from django.core.management.base import BaseCommand
from django.core.cache import cache
import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, project_root)

from src.data.data_manager import DataManager
from src.models import StockBasic
from src.utils.database import DatabaseManager


class Command(BaseCommand):
    help = '从Tushare初始化股票基础数据到MySQL数据库'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=0,
            help='限制获取的股票数量，0表示全部'
        )
        parser.add_argument(
            '--clear-cache',
            action='store_true',
            help='清除Redis缓存'
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING('开始初始化股票数据...'))
        
        # 清除缓存
        if options['clear_cache']:
            cache.clear()
            self.stdout.write(self.style.SUCCESS('已清除Redis缓存'))
        
        try:
            # 初始化数据管理器
            dm = DataManager()
            self.stdout.write('数据管理器初始化成功')
            
            # 获取数据库管理器
            db_mgr = DatabaseManager()
            self.stdout.write('数据库连接成功')
            
            # 获取股票列表
            self.stdout.write('正在从Tushare获取股票列表...')
            stocks_df = dm.tushare.get_stock_list()
            
            if stocks_df is None or stocks_df.empty:
                self.stdout.write(self.style.ERROR('未能获取股票列表'))
                return
            
            # 转换为字典列表
            stocks = stocks_df.to_dict('records')
            total = len(stocks)
            
            if options['limit'] > 0:
                stocks = stocks[:options['limit']]
            
            self.stdout.write(f'获取到 {total} 只股票，准备导入 {len(stocks)} 只')
            
            # 批量插入
            success_count = 0
            error_count = 0
            
            with db_mgr.mysql_session() as session:
                for idx, stock in enumerate(stocks, 1):
                    try:
                        stock_basic = StockBasic(
                            ts_code=stock.get('ts_code'),
                            symbol=stock.get('symbol'),
                            name=stock.get('name'),
                            area=stock.get('area'),
                            industry=stock.get('industry'),
                            market=stock.get('market'),
                            list_date=stock.get('list_date')
                        )
                        session.merge(stock_basic)
                        success_count += 1
                        
                        if idx % 100 == 0:
                            session.commit()
                            self.stdout.write(f'已处理 {idx}/{len(stocks)} 只股票')
                            
                    except Exception as e:
                        error_count += 1
                        self.stdout.write(self.style.ERROR(f'导入 {stock.get("ts_code")} 失败: {e}'))
            
            self.stdout.write(self.style.SUCCESS(
                f'\n初始化完成！\n'
                f'成功: {success_count} 只\n'
                f'失败: {error_count} 只\n'
                f'总计: {len(stocks)} 只'
            ))
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'初始化失败: {str(e)}'))
            import traceback
            self.stdout.write(traceback.format_exc())
