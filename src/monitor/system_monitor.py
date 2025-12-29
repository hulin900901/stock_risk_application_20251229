"""
系统监控器
监控系统运行状态、性能指标和异常情况
"""

import psutil
import time
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from collections import deque

from src.utils.logger import logger


class SystemMonitor:
    """系统监控器"""
    
    def __init__(self, max_history: int = 1000):
        """
        初始化系统监控器
        
        Args:
            max_history: 最大历史记录数
        """
        self.max_history = max_history
        self.metrics_history = deque(maxlen=max_history)
        self.alerts = []
        self.start_time = datetime.now()
        
        logger.info("系统监控器初始化完成")
    
    def collect_metrics(self) -> Dict:
        """
        收集系统指标
        
        Returns:
            dict: 系统指标
        """
        metrics = {
            'timestamp': datetime.now(),
            'cpu': self._get_cpu_metrics(),
            'memory': self._get_memory_metrics(),
            'disk': self._get_disk_metrics(),
            'network': self._get_network_metrics(),
            'process': self._get_process_metrics()
        }
        
        self.metrics_history.append(metrics)
        return metrics
    
    def _get_cpu_metrics(self) -> Dict:
        """获取CPU指标"""
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            cpu_freq = psutil.cpu_freq()
            
            return {
                'percent': cpu_percent,
                'count': cpu_count,
                'frequency': cpu_freq.current if cpu_freq else 0
            }
        except Exception as e:
            logger.error(f"获取CPU指标失败: {e}")
            return {'percent': 0, 'count': 0, 'frequency': 0}
    
    def _get_memory_metrics(self) -> Dict:
        """获取内存指标"""
        try:
            mem = psutil.virtual_memory()
            
            return {
                'total': mem.total,
                'available': mem.available,
                'used': mem.used,
                'percent': mem.percent
            }
        except Exception as e:
            logger.error(f"获取内存指标失败: {e}")
            return {'total': 0, 'available': 0, 'used': 0, 'percent': 0}
    
    def _get_disk_metrics(self) -> Dict:
        """获取磁盘指标"""
        try:
            disk = psutil.disk_usage('/')
            
            return {
                'total': disk.total,
                'used': disk.used,
                'free': disk.free,
                'percent': disk.percent
            }
        except Exception as e:
            logger.error(f"获取磁盘指标失败: {e}")
            return {'total': 0, 'used': 0, 'free': 0, 'percent': 0}
    
    def _get_network_metrics(self) -> Dict:
        """获取网络指标"""
        try:
            net = psutil.net_io_counters()
            
            return {
                'bytes_sent': net.bytes_sent,
                'bytes_recv': net.bytes_recv,
                'packets_sent': net.packets_sent,
                'packets_recv': net.packets_recv
            }
        except Exception as e:
            logger.error(f"获取网络指标失败: {e}")
            return {'bytes_sent': 0, 'bytes_recv': 0, 'packets_sent': 0, 'packets_recv': 0}
    
    def _get_process_metrics(self) -> Dict:
        """获取当前进程指标"""
        try:
            process = psutil.Process()
            
            with process.oneshot():
                return {
                    'cpu_percent': process.cpu_percent(),
                    'memory_percent': process.memory_percent(),
                    'memory_info': process.memory_info()._asdict(),
                    'num_threads': process.num_threads(),
                    'num_fds': process.num_fds() if hasattr(process, 'num_fds') else 0
                }
        except Exception as e:
            logger.error(f"获取进程指标失败: {e}")
            return {'cpu_percent': 0, 'memory_percent': 0, 'memory_info': {}, 'num_threads': 0}
    
    def check_alerts(self, metrics: Dict = None) -> List[Dict]:
        """
        检查告警条件
        
        Args:
            metrics: 系统指标，如果为None则使用最新的指标
        
        Returns:
            list: 告警列表
        """
        if metrics is None:
            if not self.metrics_history:
                return []
            metrics = self.metrics_history[-1]
        
        alerts = []
        
        # CPU告警
        if metrics['cpu']['percent'] > 80:
            alerts.append({
                'type': 'cpu_high',
                'level': 'warning',
                'message': f"CPU使用率过高: {metrics['cpu']['percent']:.1f}%",
                'timestamp': metrics['timestamp']
            })
        
        # 内存告警
        if metrics['memory']['percent'] > 85:
            alerts.append({
                'type': 'memory_high',
                'level': 'warning',
                'message': f"内存使用率过高: {metrics['memory']['percent']:.1f}%",
                'timestamp': metrics['timestamp']
            })
        
        # 磁盘告警
        if metrics['disk']['percent'] > 90:
            alerts.append({
                'type': 'disk_high',
                'level': 'critical',
                'message': f"磁盘使用率过高: {metrics['disk']['percent']:.1f}%",
                'timestamp': metrics['timestamp']
            })
        
        # 记录告警
        if alerts:
            self.alerts.extend(alerts)
            for alert in alerts:
                logger.warning(f"系统告警: {alert['message']}")
        
        return alerts
    
    def get_summary(self) -> Dict:
        """获取监控摘要"""
        if not self.metrics_history:
            return {}
        
        latest = self.metrics_history[-1]
        uptime = datetime.now() - self.start_time
        
        return {
            'uptime': str(uptime),
            'uptime_seconds': uptime.total_seconds(),
            'cpu_percent': latest['cpu']['percent'],
            'memory_percent': latest['memory']['percent'],
            'disk_percent': latest['disk']['percent'],
            'total_alerts': len(self.alerts),
            'metrics_count': len(self.metrics_history)
        }
    
    def get_history(self, minutes: int = 60) -> List[Dict]:
        """
        获取历史记录
        
        Args:
            minutes: 获取最近多少分钟的数据
        
        Returns:
            list: 历史记录
        """
        cutoff = datetime.now() - timedelta(minutes=minutes)
        return [m for m in self.metrics_history if m['timestamp'] >= cutoff]
    
    def get_alerts(self, level: str = None, minutes: int = None) -> List[Dict]:
        """
        获取告警记录
        
        Args:
            level: 告警级别筛选
            minutes: 获取最近多少分钟的告警
        
        Returns:
            list: 告警记录
        """
        alerts = self.alerts
        
        if level:
            alerts = [a for a in alerts if a['level'] == level]
        
        if minutes:
            cutoff = datetime.now() - timedelta(minutes=minutes)
            alerts = [a for a in alerts if a['timestamp'] >= cutoff]
        
        return alerts
    
    def clear_alerts(self):
        """清空告警记录"""
        self.alerts = []
        logger.info("告警记录已清空")


class StrategyMonitor:
    """策略监控器"""
    
    def __init__(self):
        """初始化策略监控器"""
        self.strategies = {}  # {strategy_id: strategy_info}
        self.performance_history = deque(maxlen=10000)
        
        logger.info("策略监控器初始化完成")
    
    def register_strategy(self, strategy_id: str, strategy_info: Dict):
        """
        注册策略
        
        Args:
            strategy_id: 策略ID
            strategy_info: 策略信息
        """
        self.strategies[strategy_id] = {
            'info': strategy_info,
            'status': 'registered',
            'start_time': None,
            'trades': [],
            'metrics': {}
        }
        
        logger.info(f"注册策略: {strategy_id}")
    
    def start_strategy(self, strategy_id: str):
        """启动策略监控"""
        if strategy_id in self.strategies:
            self.strategies[strategy_id]['status'] = 'running'
            self.strategies[strategy_id]['start_time'] = datetime.now()
            logger.info(f"启动策略监控: {strategy_id}")
    
    def stop_strategy(self, strategy_id: str):
        """停止策略监控"""
        if strategy_id in self.strategies:
            self.strategies[strategy_id]['status'] = 'stopped'
            logger.info(f"停止策略监控: {strategy_id}")
    
    def record_trade(self, strategy_id: str, trade: Dict):
        """
        记录交易
        
        Args:
            strategy_id: 策略ID
            trade: 交易信息
        """
        if strategy_id in self.strategies:
            self.strategies[strategy_id]['trades'].append({
                **trade,
                'timestamp': datetime.now()
            })
    
    def update_metrics(self, strategy_id: str, metrics: Dict):
        """
        更新策略指标
        
        Args:
            strategy_id: 策略ID
            metrics: 指标数据
        """
        if strategy_id in self.strategies:
            self.strategies[strategy_id]['metrics'] = metrics
            
            # 记录历史
            self.performance_history.append({
                'strategy_id': strategy_id,
                'timestamp': datetime.now(),
                'metrics': metrics
            })
    
    def get_strategy_summary(self, strategy_id: str) -> Optional[Dict]:
        """获取策略摘要"""
        if strategy_id not in self.strategies:
            return None
        
        strategy = self.strategies[strategy_id]
        
        return {
            'strategy_id': strategy_id,
            'status': strategy['status'],
            'start_time': strategy['start_time'],
            'total_trades': len(strategy['trades']),
            'metrics': strategy['metrics']
        }
    
    def get_all_strategies(self) -> List[Dict]:
        """获取所有策略状态"""
        return [
            self.get_strategy_summary(sid)
            for sid in self.strategies.keys()
        ]


__all__ = ['SystemMonitor', 'StrategyMonitor']
