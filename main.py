"""
股票量化交易系统 - 主程序入口
Version: 1.0.0
"""

import sys
import argparse
from datetime import datetime

from config_loader import get_config
from src.utils.logger import setup_logger, get_logger
from src.utils.database import get_db_manager
from src.data.tushare_client import get_tushare_client
from src.data.data_manager import DataManager

# 初始化日志系统
setup_logger()
logger = get_logger(__name__)


def check_environment():
    """检查环境配置"""
    logger.info("=" * 60)
    logger.info("股票量化交易系统启动检查")
    logger.info("=" * 60)
    
    try:
        # 1. 检查配置
        logger.info("\n1. 检查配置文件...")
        config = get_config()
        is_valid, errors = config.validate_config()
        
        if not is_valid:
            logger.error("配置验证失败:")
            for error in errors:
                logger.error(f"  - {error}")
            logger.info("\n请参考 README_CONFIG.md 完成配置")
            return False
        
        logger.info("✓ 配置验证通过")
        
        # 2. 检查数据库连接
        logger.info("\n2. 检查数据库连接...")
        db_manager = get_db_manager()
        db_results = db_manager.test_all_connections()
        
        all_ok = True
        for db_name, status in db_results.items():
            if status is None:
                logger.info(f"  {db_name}: 未启用")
            elif status:
                logger.info(f"  {db_name}: ✓ 连接成功")
            else:
                logger.error(f"  {db_name}: ✗ 连接失败")
                all_ok = False
        
        if not all_ok:
            logger.error("数据库连接检查失败")
            logger.info("请检查数据库配置和服务状态")
            return False
        
        logger.info("✓ 数据库连接正常")
        
        # 3. 检查数据源
        logger.info("\n3. 检查数据源...")
        try:
            tushare_client = get_tushare_client()
            logger.info("  Tushare: ✓ 初始化成功")
        except Exception as e:
            logger.error(f"  Tushare: ✗ 初始化失败 - {e}")
            logger.info("请在 .env 文件中设置 TUSHARE_TOKEN")
            return False
        
        logger.info("✓ 数据源检查通过")
        
        logger.info("\n" + "=" * 60)
        logger.info("系统环境检查完成 - 一切正常！")
        logger.info("=" * 60)
        return True
        
    except Exception as e:
        logger.error(f"环境检查失败: {e}", exc_info=True)
        return False


def show_system_info():
    """显示系统信息"""
    config = get_config()
    
    print("\n" + "=" * 60)
    print("股票量化交易系统")
    print("=" * 60)
    print(f"版本: {config.get('system.version', '1.0.0')}")
    print(f"环境: {config.get('system.environment', 'development')}")
    print(f"时区: {config.get('system.timezone', 'Asia/Shanghai')}")
    print(f"调试模式: {'开启' if config.is_debug() else '关闭'}")
    print("=" * 60)


def test_data_fetch():
    """测试数据获取功能"""
    logger.info("\n开始测试数据获取功能...")
    
    try:
        # 使用DataManager统一入口：Tushare频控/权限不足时会自动回退到AkShare
        manager = DataManager(primary_source='tushare', use_cache=False)
        
        # 测试1: 获取股票列表
        logger.info("\n测试1: 获取股票列表")
        stocks = manager.get_stock_list()
        if stocks is None or stocks.empty:
            logger.error("✗ 获取股票列表失败（可能是Tushare频控/网络问题）")
            return False
        logger.info(f"✓ 成功获取 {len(stocks)} 只股票")
        print(f"\n前5只股票:")
        print(stocks.head())
        
        # 测试2: 获取日线数据
        logger.info("\n测试2: 获取日线数据 (以平安银行 000001.SZ 为例)")
        daily_data = manager.get_stock_daily('000001.SZ')
        if daily_data is not None and not daily_data.empty:
            logger.info(f"✓ 成功获取 {len(daily_data)} 条日线数据")
            print(f"\n最近5天的数据:")
            print(daily_data.head())
        else:
            logger.warning("未获取到数据")
        
        # 测试3: 判断交易日
        logger.info("\n测试3: 判断今天是否为交易日")
        today = datetime.now().strftime('%Y%m%d')
        is_trading = manager.is_trade_day(today)
        logger.info(f"✓ 今天 ({today}) {'是' if is_trading else '不是'}交易日")
        
        logger.info("\n✓ 数据获取功能测试完成")
        return True
        
    except Exception as e:
        logger.error(f"数据获取测试失败: {e}", exc_info=True)
        return False


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='股票量化交易系统',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py --check          # 检查环境配置
  python main.py --test           # 测试数据获取
  python main.py --info           # 显示系统信息
  python main.py --all            # 运行所有测试
        """
    )
    
    parser.add_argument('--check', action='store_true', help='检查环境配置')
    parser.add_argument('--test', action='store_true', help='测试数据获取')
    parser.add_argument('--info', action='store_true', help='显示系统信息')
    parser.add_argument('--all', action='store_true', help='运行所有测试')
    
    args = parser.parse_args()
    
    # 如果没有参数，显示帮助信息
    if not any(vars(args).values()):
        show_system_info()
        parser.print_help()
        return
    
    # 显示系统信息
    if args.info or args.all:
        show_system_info()
    
    # 检查环境
    if args.check or args.all:
        if not check_environment():
            logger.error("\n环境检查未通过，请修复问题后重试")
            sys.exit(1)
    
    # 测试数据获取
    if args.test or args.all:
        if not test_data_fetch():
            logger.error("\n数据获取测试失败")
            sys.exit(1)
    
    logger.info("\n所有测试完成！")
    logger.info("系统已就绪，可以开始使用")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("\n程序被用户中断")
        sys.exit(0)
    except Exception as e:
        logger.error(f"程序异常退出: {e}", exc_info=True)
        sys.exit(1)
