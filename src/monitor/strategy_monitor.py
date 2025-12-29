"""
策略监控模块 - 监控策略运行状态和性能
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import time
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict
from src.utils.logger import get_logger
from src.models.database import Database, Strategy, StrategyPerformance
from src.monitor.alert_notifier import AlertNotifier

logger = get_logger(__name__)


class StrategyMonitor:
    """
    策略监控器
    
    监控策略的运行状态、性能指标、信号生成等
    """
    
    def __init__(self, check_interval: int = 60):
        """
        初始化
        
        Args:
            check_interval: 检查间隔（秒）
        """
        self.check_interval = check_interval
        self.db = Database()
        self.notifier = AlertNotifier()
        
        # 监控数据
        self.strategy_stats = defaultdict(dict)
        self.last_check_time = {}
        self.alert_history = defaultdict(list)
        
        # 监控阈值
        self.thresholds = {
            'max_drawdown': -0.20,      # 最大回撤阈值
            'min_sharpe': 0.5,          # 最低夏普比率
            'max_loss_streak': 5,       # 最大连续亏损次数
            'max_position_loss': -0.10, # 单笔最大亏损
        }
    
    def set_threshold(self, key: str, value: float):
        """
        设置监控阈值
        
        Args:
            key: 阈值类型
            value: 阈值
        """
        self.thresholds[key] = value
        logger.info(f"设置阈值: {key} = {value}")
    
    def check_strategy(self, strategy_id: int) -> Dict:
        """
        检查单个策略状态
        
        Args:
            strategy_id: 策略ID
            
        Returns:
            检查结果
        """
        try:
            session = self.db.get_session()
            
            # 获取策略信息
            strategy = session.query(Strategy).filter(
                Strategy.id == strategy_id
            ).first()
            
            if not strategy:
                return {'status': 'error', 'message': '策略不存在'}
            
            # 获取最新性能数据
            performance = session.query(StrategyPerformance).filter(
                StrategyPerformance.strategy_id == strategy_id
            ).order_by(StrategyPerformance.created_at.desc()).first()
            
            result = {
                'strategy_id': strategy_id,
                'strategy_name': strategy.name,
                'status': strategy.status,
                'last_check': datetime.now(),
                'alerts': []
            }
            
            if not performance:
                result['status'] = 'no_data'
                result['alerts'].append({
                    'level': 'warning',
                    'message': '暂无性能数据'
                })
                return result
            
            # 检查回撤
            if performance.max_drawdown < self.thresholds['max_drawdown']:
                result['alerts'].append({
                    'level': 'critical',
                    'type': 'max_drawdown',
                    'message': f"回撤过大: {performance.max_drawdown:.2%}",
                    'value': performance.max_drawdown
                })
            
            # 检查夏普比率
            if performance.sharpe_ratio < self.thresholds['min_sharpe']:
                result['alerts'].append({
                    'level': 'warning',
                    'type': 'low_sharpe',
                    'message': f"夏普比率过低: {performance.sharpe_ratio:.2f}",
                    'value': performance.sharpe_ratio
                })
            
            # 检查胜率
            if performance.win_rate < 0.40:
                result['alerts'].append({
                    'level': 'warning',
                    'type': 'low_win_rate',
                    'message': f"胜率过低: {performance.win_rate:.2%}",
                    'value': performance.win_rate
                })
            
            # 记录统计数据
            self.strategy_stats[strategy_id] = {
                'total_return': performance.total_return,
                'sharpe_ratio': performance.sharpe_ratio,
                'max_drawdown': performance.max_drawdown,
                'win_rate': performance.win_rate,
                'last_update': datetime.now()
            }
            
            self.last_check_time[strategy_id] = datetime.now()
            
            # 发送告警
            for alert in result['alerts']:
                if alert['level'] == 'critical':
                    self._send_alert(strategy.name, alert)
            
            return result
            
        except Exception as e:
            logger.error(f"检查策略失败: {e}")
            return {'status': 'error', 'message': str(e)}
        finally:
            session.close()
    
    def check_all_strategies(self) -> List[Dict]:
        """
        检查所有活跃策略
        
        Returns:
            检查结果列表
        """
        try:
            session = self.db.get_session()
            
            # 获取所有活跃策略
            strategies = session.query(Strategy).filter(
                Strategy.status == 'active'
            ).all()
            
            results = []
            for strategy in strategies:
                result = self.check_strategy(strategy.id)
                results.append(result)
            
            logger.info(f"检查了 {len(results)} 个策略")
            return results
            
        except Exception as e:
            logger.error(f"批量检查策略失败: {e}")
            return []
        finally:
            session.close()
    
    def monitor_positions(self, strategy_id: int) -> Dict:
        """
        监控策略持仓
        
        Args:
            strategy_id: 策略ID
            
        Returns:
            监控结果
        """
        try:
            session = self.db.get_session()
            
            from src.models.database import Position
            
            # 获取当前持仓
            positions = session.query(Position).filter(
                Position.strategy_id == strategy_id,
                Position.status == 'open'
            ).all()
            
            result = {
                'strategy_id': strategy_id,
                'total_positions': len(positions),
                'position_alerts': []
            }
            
            for position in positions:
                # 计算盈亏
                profit_loss_pct = (position.current_price - position.entry_price) / position.entry_price
                
                # 检查单笔亏损
                if profit_loss_pct < self.thresholds['max_position_loss']:
                    result['position_alerts'].append({
                        'level': 'critical',
                        'symbol': position.symbol,
                        'message': f"持仓亏损过大: {profit_loss_pct:.2%}",
                        'profit_loss_pct': profit_loss_pct
                    })
                
                # 检查持仓时间
                holding_days = (datetime.now() - position.entry_time).days
                if holding_days > 30:
                    result['position_alerts'].append({
                        'level': 'warning',
                        'symbol': position.symbol,
                        'message': f"持仓时间过长: {holding_days} 天",
                        'holding_days': holding_days
                    })
            
            return result
            
        except Exception as e:
            logger.error(f"监控持仓失败: {e}")
            return {'status': 'error', 'message': str(e)}
        finally:
            session.close()
    
    def get_strategy_health_score(self, strategy_id: int) -> float:
        """
        计算策略健康度评分
        
        Args:
            strategy_id: 策略ID
            
        Returns:
            健康度评分 (0-100)
        """
        stats = self.strategy_stats.get(strategy_id)
        if not stats:
            return 50.0  # 默认分数
        
        score = 100.0
        
        # 根据各项指标扣分
        # 1. 收益率
        if stats['total_return'] < 0:
            score -= 20
        elif stats['total_return'] < 0.05:
            score -= 10
        
        # 2. 夏普比率
        if stats['sharpe_ratio'] < 0.5:
            score -= 20
        elif stats['sharpe_ratio'] < 1.0:
            score -= 10
        
        # 3. 最大回撤
        if stats['max_drawdown'] < -0.20:
            score -= 30
        elif stats['max_drawdown'] < -0.10:
            score -= 15
        
        # 4. 胜率
        if stats['win_rate'] < 0.40:
            score -= 20
        elif stats['win_rate'] < 0.50:
            score -= 10
        
        return max(0.0, min(100.0, score))
    
    def get_strategy_summary(self, strategy_id: int) -> Dict:
        """
        获取策略监控摘要
        
        Args:
            strategy_id: 策略ID
            
        Returns:
            监控摘要
        """
        check_result = self.check_strategy(strategy_id)
        position_result = self.monitor_positions(strategy_id)
        health_score = self.get_strategy_health_score(strategy_id)
        
        return {
            'strategy_id': strategy_id,
            'health_score': health_score,
            'status': check_result.get('status'),
            'alerts': check_result.get('alerts', []),
            'position_alerts': position_result.get('position_alerts', []),
            'stats': self.strategy_stats.get(strategy_id),
            'last_check': self.last_check_time.get(strategy_id)
        }
    
    def get_all_summaries(self) -> List[Dict]:
        """
        获取所有策略的监控摘要
        
        Returns:
            摘要列表
        """
        try:
            session = self.db.get_session()
            
            strategies = session.query(Strategy).filter(
                Strategy.status == 'active'
            ).all()
            
            summaries = []
            for strategy in strategies:
                summary = self.get_strategy_summary(strategy.id)
                summaries.append(summary)
            
            # 按健康度排序
            summaries.sort(key=lambda x: x['health_score'], reverse=True)
            
            return summaries
            
        except Exception as e:
            logger.error(f"获取摘要失败: {e}")
            return []
        finally:
            session.close()
    
    def _send_alert(self, strategy_name: str, alert: Dict):
        """
        发送告警通知
        
        Args:
            strategy_name: 策略名称
            alert: 告警信息
        """
        try:
            # 检查是否重复告警（1小时内）
            alert_key = f"{strategy_name}_{alert['type']}"
            recent_alerts = self.alert_history[alert_key]
            
            if recent_alerts:
                last_alert_time = recent_alerts[-1]
                if datetime.now() - last_alert_time < timedelta(hours=1):
                    return  # 跳过重复告警
            
            # 发送告警
            message = f"策略告警: {strategy_name}\n{alert['message']}"
            self.notifier.send_notification('strategy_alert', message, alert['level'])
            
            # 记录告警历史
            self.alert_history[alert_key].append(datetime.now())
            
            # 只保留最近10条告警记录
            if len(self.alert_history[alert_key]) > 10:
                self.alert_history[alert_key] = self.alert_history[alert_key][-10:]
            
        except Exception as e:
            logger.error(f"发送告警失败: {e}")
    
    def start_monitoring(self):
        """启动持续监控"""
        logger.info("启动策略监控")
        
        while True:
            try:
                results = self.check_all_strategies()
                
                critical_count = sum(
                    1 for r in results 
                    for a in r.get('alerts', []) 
                    if a['level'] == 'critical'
                )
                
                if critical_count > 0:
                    logger.warning(f"发现 {critical_count} 个严重告警")
                
                time.sleep(self.check_interval)
                
            except KeyboardInterrupt:
                logger.info("停止监控")
                break
            except Exception as e:
                logger.error(f"监控异常: {e}")
                time.sleep(self.check_interval)


# 便捷函数
def create_strategy_monitor(check_interval: int = 60) -> StrategyMonitor:
    """
    创建策略监控器
    
    Args:
        check_interval: 检查间隔（秒）
        
    Returns:
        监控器实例
    """
    return StrategyMonitor(check_interval)


if __name__ == "__main__":
    # 测试代码
    print("策略监控测试\n")
    
    monitor = create_strategy_monitor(check_interval=10)
    
    # 设置阈值
    monitor.set_threshold('max_drawdown', -0.15)
    monitor.set_threshold('min_sharpe', 1.0)
    
    # 检查所有策略
    print("检查所有策略...")
    results = monitor.check_all_strategies()
    
    for result in results:
        print(f"\n策略: {result.get('strategy_name')}")
        print(f"状态: {result.get('status')}")
        
        if result.get('alerts'):
            print("告警:")
            for alert in result['alerts']:
                print(f"  [{alert['level']}] {alert['message']}")
    
    # 获取摘要
    print("\n\n策略健康度摘要:")
    summaries = monitor.get_all_summaries()
    
    for summary in summaries:
        print(f"\n策略ID: {summary['strategy_id']}")
        print(f"健康度: {summary['health_score']:.1f}/100")
        if summary['stats']:
            print(f"收益率: {summary['stats']['total_return']:.2%}")
            print(f"夏普比率: {summary['stats']['sharpe_ratio']:.2f}")
