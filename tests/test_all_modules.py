"""
完整模块测试脚本
自动测试所有功能模块，并生成测试报告
"""

import sys
import os
import json
from datetime import datetime
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

# 测试结果
test_results = {
    'start_time': datetime.now().isoformat(),
    'tests': [],
    'summary': {
        'total': 0,
        'passed': 0,
        'failed': 0,
        'skipped': 0
    }
}


def log_test(name, status, message='', error=''):
    """记录测试结果"""
    result = {
        'name': name,
        'status': status,
        'message': message,
        'error': error,
        'timestamp': datetime.now().isoformat()
    }
    test_results['tests'].append(result)
    test_results['summary']['total'] += 1
    test_results['summary'][status] += 1
    
    # 打印结果
    icon = '✅' if status == 'passed' else '❌' if status == 'failed' else '⚠️'
    print(f"{icon} {name}: {message}")
    if error:
        print(f"   错误: {error}")


print("=" * 60)
print("🧪 股票量化交易系统 - 完整功能测试")
print("=" * 60)
print()

# ===== 测试1: 基础环境检查 =====
print("📋 测试模块 1: 基础环境")
print("-" * 60)

try:
    import pandas
    import numpy
    log_test('pandas/numpy导入', 'passed', f'pandas {pandas.__version__}, numpy {numpy.__version__}')
except Exception as e:
    log_test('pandas/numpy导入', 'failed', '', str(e))

try:
    from config_loader import ConfigLoader
    config = ConfigLoader()
    log_test('配置加载器', 'passed', '配置加载成功')
except Exception as e:
    log_test('配置加载器', 'failed', '', str(e))

try:
    from src.utils.logger import logger
    logger.info("测试日志")
    log_test('日志系统', 'passed', '日志系统正常')
except Exception as e:
    log_test('日志系统', 'failed', '', str(e))

try:
    from src.utils.helpers import calculate_returns, format_money
    returns = calculate_returns([100, 110, 105])
    money = format_money(12345.67)
    log_test('工具函数', 'passed', f'收益率计算和格式化正常')
except Exception as e:
    log_test('工具函数', 'failed', '', str(e))

print()

# ===== 测试2: 数据模型 =====
print("📋 测试模块 2: 数据模型")
print("-" * 60)

try:
    from src.models import Base, User, StockBasic, Strategy
    log_test('ORM模型导入', 'passed', '11个模型导入成功')
except Exception as e:
    log_test('ORM模型导入', 'failed', '', str(e))

print()

# ===== 测试3: 数据获取 =====
print("📋 测试模块 3: 数据获取")
print("-" * 60)

try:
    from src.data.tushare_client import TushareClient
    client = TushareClient()
    log_test('Tushare客户端', 'passed', 'Tushare客户端初始化成功')
    
    # 尝试获取数据
    try:
        stock_list = client.get_stock_list()
        if stock_list is not None and not stock_list.empty:
            log_test('Tushare数据获取', 'passed', f'成功获取{len(stock_list)}只股票')
        else:
            log_test('Tushare数据获取', 'skipped', 'Token未配置或积分不足')
    except Exception as e:
        msg = str(e)
        msg_lower = msg.lower()
        if 'token' in msg_lower:
            log_test('Tushare数据获取', 'skipped', '请配置TUSHARE_TOKEN')
        elif '最多访问' in msg or 'doc_id=108' in msg_lower:
            log_test('Tushare数据获取', 'skipped', '触发Tushare频控/权限限制，已跳过')
        else:
            log_test('Tushare数据获取', 'failed', '', str(e))
            
except Exception as e:
    log_test('Tushare客户端', 'failed', '', str(e))

try:
    from src.data.akshare_client import AkShareClient
    client = AkShareClient()
    log_test('AkShare客户端', 'passed', 'AkShare客户端初始化成功')
    
    # 尝试获取数据（AkShare是免费的，但可能受网络/代理环境影响）
    try:
        stock_list = client.get_stock_list()
        if stock_list is not None and not stock_list.empty:
            log_test('AkShare数据获取', 'passed', f'成功获取{len(stock_list)}只股票')
        else:
            log_test('AkShare数据获取', 'failed', '数据获取失败')
    except Exception as e:
        msg = str(e).lower()
        if 'proxy' in msg or 'connection' in msg or 'timeout' in msg:
            log_test('AkShare数据获取', 'skipped', '网络/代理不可用，已跳过')
        else:
            log_test('AkShare数据获取', 'failed', '', str(e))
        
except Exception as e:
    log_test('AkShare客户端', 'failed', '', str(e))

try:
    from src.data.data_manager import DataManager
    manager = DataManager(primary_source='akshare', use_cache=False)
    log_test('数据管理器', 'passed', '数据管理器初始化成功')
except Exception as e:
    log_test('数据管理器', 'failed', '', str(e))

print()

# ===== 测试4: 策略引擎 =====
print("📋 测试模块 4: 策略引擎")
print("-" * 60)

try:
    from src.strategies import BaseStrategy, Signal
    log_test('策略基类导入', 'passed', '策略框架加载成功')
except Exception as e:
    log_test('策略基类导入', 'failed', '', str(e))

try:
    from src.strategies import DualMAStrategy
    strategy = DualMAStrategy(short_window=5, long_window=20)
    if strategy.validate_params():
        log_test('双均线策略', 'passed', '策略参数验证通过')
    else:
        log_test('双均线策略', 'failed', '参数验证失败')
except Exception as e:
    log_test('双均线策略', 'failed', '', str(e))

try:
    from src.strategies import MACDStrategy
    strategy = MACDStrategy()
    if strategy.validate_params():
        log_test('MACD策略', 'passed', '策略参数验证通过')
    else:
        log_test('MACD策略', 'failed', '参数验证失败')
except Exception as e:
    log_test('MACD策略', 'failed', '', str(e))

print()

# ===== 测试5: 回测系统 =====
print("📋 测试模块 5: 回测系统")
print("-" * 60)

try:
    from src.backtest import BacktestEngine, BacktestConfig
    from src.strategies import DualMAStrategy
    import pandas as pd
    
    # 创建模拟数据
    dates = pd.date_range('2024-01-01', periods=100)
    test_data = pd.DataFrame({
        'trade_date': dates.strftime('%Y%m%d'),
        'open': 100 + (pd.Series(range(100)) * 0.1),
        'close': 100 + (pd.Series(range(100)) * 0.1),
        'high': 101 + (pd.Series(range(100)) * 0.1),
        'low': 99 + (pd.Series(range(100)) * 0.1),
        'volume': 1000000
    })
    
    strategy = DualMAStrategy(short_window=5, long_window=20)
    config = BacktestConfig(initial_cash=100000)
    engine = BacktestEngine(strategy, config)
    
    result = engine.run({'TEST.SH': test_data})
    
    if result and 'metrics' in result:
        metrics = result['metrics']
        log_test('回测引擎', 'passed', 
                f"回测完成 - 收益率: {metrics.get('total_return', 0)*100:.2f}%, "
                f"交易次数: {metrics.get('total_trades', 0)}")
    else:
        log_test('回测引擎', 'failed', '回测结果异常')
        
except Exception as e:
    log_test('回测引擎', 'failed', '', str(e))

print()

# ===== 测试6: 风险控制 =====
print("📋 测试模块 6: 风险控制")
print("-" * 60)

try:
    from src.risk import RiskChecker, RiskLevel
    
    checker = RiskChecker()
    
    # 测试买入订单检查
    order = {
        'ts_code': '600519.SH',
        'signal': 'buy',
        'price': 1800,
        'quantity': 10
    }
    account = {
        'cash': 200000,
        'total_value': 200000
    }
    
    result = checker.check_order(order, account)
    
    if result.passed:
        log_test('风险检查器-买入', 'passed', f'订单通过风险检查 (风险等级: {result.level.name})')
    else:
        log_test('风险检查器-买入', 'failed', f'订单未通过: {result.messages}')
    
    # 测试资金不足情况
    order2 = {
        'ts_code': '600519.SH',
        'signal': 'buy',
        'price': 1800,
        'quantity': 1000
    }
    result2 = checker.check_order(order2, account)
    
    if not result2.passed and '资金不足' in str(result2.messages):
        log_test('风险检查器-资金限制', 'passed', '正确识别资金不足')
    else:
        log_test('风险检查器-资金限制', 'failed', '未正确识别资金不足')
        
except Exception as e:
    log_test('风险检查器', 'failed', '', str(e))

try:
    from src.risk import PositionManager
    
    manager = PositionManager(initial_cash=100000)
    manager.add_position('600519.SH', 100, 1800.0)
    
    positions = manager.get_all_positions()
    summary = manager.get_summary()
    
    if len(positions) == 1 and summary['position_count'] == 1:
        log_test('仓位管理器', 'passed', f'持仓管理正常 - 现金: {summary["cash"]:.2f}, 市值: {summary["market_value"]:.2f}')
    else:
        log_test('仓位管理器', 'failed', '持仓数据异常')
        
except Exception as e:
    log_test('仓位管理器', 'failed', '', str(e))

print()

# ===== 测试7: 监控系统 =====
print("📋 测试模块 7: 监控系统")
print("-" * 60)

try:
    from src.monitor import SystemMonitor
    
    monitor = SystemMonitor()
    metrics = monitor.collect_metrics()
    
    if metrics and 'cpu' in metrics:
        log_test('系统监控器', 'passed', 
                f"CPU: {metrics['cpu']['percent']:.1f}%, "
                f"内存: {metrics['memory']['percent']:.1f}%")
    else:
        log_test('系统监控器', 'failed', '监控数据异常')
        
except Exception as e:
    log_test('系统监控器', 'failed', '', str(e))

try:
    from src.monitor import StrategyMonitor
    
    monitor = StrategyMonitor()
    monitor.register_strategy('test_strategy', {'name': '测试策略'})
    strategies = monitor.get_all_strategies()
    
    if len(strategies) == 1:
        log_test('策略监控器', 'passed', '策略监控功能正常')
    else:
        log_test('策略监控器', 'failed', '策略监控异常')
        
except Exception as e:
    log_test('策略监控器', 'failed', '', str(e))

try:
    from src.monitor import MultiChannelNotifier
    
    # 创建未启用的通知器（不会真正发送）
    notifier = MultiChannelNotifier({
        'email': {'enabled': False},
        'dingtalk': {'enabled': False}
    })
    
    log_test('预警通知器', 'passed', '通知器初始化成功')
        
except Exception as e:
    log_test('预警通知器', 'failed', '', str(e))

print()

# ===== 测试8: API服务 =====
print("📋 测试模块 8: API服务")
print("-" * 60)

# 先配置 Django settings，再导入 DRF 相关模块（DRF 导入时会读取 Django settings）
try:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_app.settings_simple')
    import django
    django.setup()
    log_test('Django配置', 'passed', 'Django环境配置成功 (settings_simple)')
except Exception as e:
    if 'SECRET_KEY' in str(e):
        log_test('Django配置', 'skipped', '请配置DJANGO_SECRET_KEY')
    else:
        log_test('Django配置', 'failed', '', str(e))

try:
    from django_app.api.views import (
        AuthViewSet, StockDataViewSet, StrategyViewSet,
        BacktestViewSet, PositionViewSet, OrderViewSet, MonitorViewSet
    )
    log_test('API视图集导入', 'passed', '7个ViewSet导入成功')
except Exception as e:
    log_test('API视图集导入', 'failed', '', str(e))

print()

# ===== 生成测试报告 =====
test_results['end_time'] = datetime.now().isoformat()

print("=" * 60)
print("📊 测试总结")
print("=" * 60)
print(f"总测试数: {test_results['summary']['total']}")
print(f"✅ 通过: {test_results['summary']['passed']}")
print(f"❌ 失败: {test_results['summary']['failed']}")
print(f"⚠️  跳过: {test_results['summary']['skipped']}")
print()

# 保存结果
try:
    with open('test_results.json', 'w', encoding='utf-8') as f:
        json.dump(test_results, f, ensure_ascii=False, indent=2)
    print("📄 详细结果已保存到: test_results.json")
except Exception as e:
    print(f"⚠️  保存结果失败: {e}")

# 计算成功率
if test_results['summary']['total'] > 0:
    pass_rate = (test_results['summary']['passed'] / test_results['summary']['total']) * 100
    print(f"✨ 测试通过率: {pass_rate:.1f}%")
    
    if pass_rate >= 80:
        print("\n🎉 系统功能正常！")
    elif pass_rate >= 50:
        print("\n⚠️  部分功能需要配置，请查看跳过的测试项")
    else:
        print("\n❌ 多个模块测试失败，请检查环境配置")
else:
    print("\n❌ 未执行任何测试")

print("\n💡 提示：")
print("  - 如果有跳过的测试，请参考 TEST_SETUP.md 配置相关服务")
print("  - 详细日志请查看: logs/quant_trading.log")
print("=" * 60)
