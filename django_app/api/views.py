"""
API ViewSets - 完整的CRUD操作与数据库集成
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.cache import cache
from datetime import datetime

from src.data.data_manager import DataManager
from src.data.data_manager_enhanced import enhanced_data_manager
from src.monitor.system_monitor import SystemMonitor
from src.visualization.chart_service import ChartService
from src.optimization.parameter_optimizer import optimize_strategy_parameters
from .serializers import *
from .services import StrategyService, BacktestService, TradingService, PerformanceService

# 使用增强的数据管理器，支持自动持久化
data_manager = enhanced_data_manager
chart_service = ChartService()


class AuthViewSet(viewsets.ViewSet):
    """认证相关API"""
    
    permission_classes = [AllowAny]
    
    @action(detail=False, methods=['post'])
    def login(self, request):
        """用户登录"""
        username = request.data.get('username')
        password = request.data.get('password')
        
        user = authenticate(username=username, password=password)
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            return Response({
                'token': token.key,
                'user_id': user.id,
                'username': user.username,
                'email': user.email
            })
        
        return Response(
            {'error': '用户名或密码错误'},
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def logout(self, request):
        """用户登出"""
        request.user.auth_token.delete()
        return Response({'message': '登出成功'})
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def profile(self, request):
        """获取用户信息"""
        serializer = UserSerializer({
            'id': request.user.id,
            'username': request.user.username,
            'email': request.user.email,
            'created_at': request.user.date_joined,
            'updated_at': request.user.date_joined
        })
        return Response(serializer.data)


class StockDataViewSet(viewsets.ViewSet):
    """股票数据API"""
    
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def filter_options(self, request):
        """获取筛选字段的可选值"""
        try:
            cache_key = 'stocks:filter_options'
            cached = cache.get(cache_key)
            if cached:
                return Response(cached)
            
            stocks = data_manager.get_stock_list()
            if stocks is None or stocks.empty:
                return Response({'error': '获取数据失败'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            options = {}
            
            # area 地区
            if 'area' in stocks.columns:
                areas = stocks['area'].dropna().unique().tolist()
                options['area'] = sorted([a for a in areas if a])
            
            # industry 行业
            if 'industry' in stocks.columns:
                industries = stocks['industry'].dropna().unique().tolist()
                options['industry'] = sorted([i for i in industries if i])
            
            # market 市场
            if 'market' in stocks.columns:
                markets = stocks['market'].dropna().unique().tolist()
                options['market'] = sorted([m for m in markets if m])
            
            # list_status 上市状态
            if 'list_status' in stocks.columns:
                statuses = stocks['list_status'].dropna().unique().tolist()
                options['list_status'] = sorted([s for s in statuses if s])
            
            # 缓存 5 分钟
            cache.set(cache_key, options, 300)
            
            return Response(options)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def list(self, request):
        """获取股票列表"""
        try:
            search = request.query_params.get('search', '').strip()
            area = request.query_params.get('area', '').strip()
            industry = request.query_params.get('industry', '').strip()
            market = request.query_params.get('market', '').strip()
            list_status = request.query_params.get('list_status', '').strip()
            ordering = request.query_params.get('ordering', 'ts_code').strip()
            limit = int(request.query_params.get('limit', '100'))
            offset = int(request.query_params.get('offset', '0'))
            
            stocks = data_manager.get_stock_list()
            if stocks is not None:
                # 搜索过滤
                if search:
                    mask = (stocks['ts_code'].str.contains(search, case=False, na=False) | 
                            stocks['name'].str.contains(search, case=False, na=False) | 
                            stocks['symbol'].str.contains(search, case=False, na=False))
                    stocks = stocks[mask]
                
                # area 地区筛选
                if area and 'area' in stocks.columns:
                    stocks = stocks[stocks['area'] == area]
                
                # industry 行业筛选
                if industry and 'industry' in stocks.columns:
                    stocks = stocks[stocks['industry'] == industry]
                
                # market 市场筛选
                if market and 'market' in stocks.columns:
                    stocks = stocks[stocks['market'] == market]
                
                # list_status 上市状态筛选
                if list_status and 'list_status' in stocks.columns:
                    stocks = stocks[stocks['list_status'] == list_status]
                
                # 排序
                if ordering:
                    ascending = True
                    if ordering.startswith('-'):
                        ascending = False
                        ordering = ordering[1:]
                    
                    if ordering in stocks.columns:
                        stocks = stocks.sort_values(by=ordering, ascending=ascending)
                
                total = len(stocks)
                stocks_page = stocks.iloc[offset:offset+limit]
                
                return Response({
                    'count': total,
                    'next': f'?limit={limit}&offset={offset+limit}' if offset+limit < total else None,
                    'previous': f'?limit={limit}&offset={max(0, offset-limit)}' if offset > 0 else None,
                    'results': stocks_page.to_dict('records')
                })
            return Response({'error': '获取数据失败'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, pk=None):
        """获取单只股票信息"""
        try:
            stocks = data_manager.get_stock_list()
            if stocks is not None:
                stock = stocks[stocks['ts_code'] == pk]
                if not stock.empty:
                    return Response(stock.iloc[0].to_dict())
            return Response({'error': '股票不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def daily(self, request, pk=None):
        """获取日线数据"""
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        try:
            data = data_manager.get_stock_daily(pk, start_date, end_date)
            if data is not None and not data.empty:
                return Response({
                    'ts_code': pk,
                    'count': len(data),
                    'data': data.to_dict('records')
                })
            return Response({'error': '获取数据失败'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def realtime(self, request, pk=None):
        """获取实时行情"""
        try:
            data = data_manager.get_stock_realtime(pk)
            if data is not None and not data.empty:
                return Response(data.iloc[0].to_dict())
            return Response({'error': '获取数据失败'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def financial(self, request, pk=None):
        """获取财务数据"""
        try:
            data = data_manager.get_stock_financial(pk)
            if data is not None and not data.empty:
                return Response(data.to_dict('records'))
            return Response({'error': '获取数据失败'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def snapshot(self, request):
        """获取股票快照数据（基本信息+实时行情）用于选股"""
        try:
            limit = int(request.query_params.get('limit', '100'))
            search = request.query_params.get('search', '').strip()
            
            # 缓存key
            cache_key = f"stocks:snapshot:{search or 'all'}:{limit}"
            cached = cache.get(cache_key)
            if cached:
                return Response(cached)
            
            # 获取股票基本信息
            stocks = data_manager.get_stock_list()
            if stocks is None or stocks.empty:
                return Response({'error': '获取股票列表失败'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # 搜索过滤
            if search:
                mask = (stocks['ts_code'].str.contains(search, case=False, na=False) | 
                        stocks['name'].str.contains(search, case=False, na=False) | 
                        stocks['symbol'].str.contains(search, case=False, na=False))
                stocks = stocks[mask]
            
            stocks = stocks.head(limit)
            
            # 获取实时行情（批量）
            ts_codes = stocks['ts_code'].tolist()
            realtime_data = data_manager.get_stock_realtime(ts_codes)
            
            # 合并数据
            results = []
            for _, stock in stocks.iterrows():
                ts_code = stock['ts_code']
                item = {
                    'ts_code': ts_code,
                    'symbol': stock.get('symbol', ''),
                    'name': stock.get('name', ''),
                    'market': stock.get('market', ''),
                    'list_date': stock.get('list_date', ''),
                }
                
                # 添加实时行情数据
                if realtime_data is not None and not realtime_data.empty:
                    rt_row = realtime_data[realtime_data['ts_code'] == ts_code]
                    if not rt_row.empty:
                        rt = rt_row.iloc[0]
                        item.update({
                            'price': float(rt.get('price', 0) or 0),
                            'change': float(rt.get('change', 0) or 0),
                            'pct_change': float(rt.get('pct_change', 0) or 0),
                            'volume': float(rt.get('volume', 0) or 0),
                            'amount': float(rt.get('amount', 0) or 0),
                            'amplitude': float(rt.get('amplitude', 0) or 0),
                            'turnover_rate': float(rt.get('turnover_rate', 0) or 0),
                            'volume_ratio': float(rt.get('volume_ratio', 1) or 1),
                            'pe': float(rt.get('pe', 0) or 0),
                            'pb': float(rt.get('pb', 0) or 0),
                            'total_mv': float(rt.get('total_mv', 0) or 0),
                            'circ_mv': float(rt.get('circ_mv', 0) or 0),
                        })
                    else:
                        # 没有实时数据，填充默认值
                        item.update({
                            'price': 0, 'change': 0, 'pct_change': 0,
                            'volume': 0, 'amount': 0, 'amplitude': 0,
                            'turnover_rate': 0, 'volume_ratio': 1,
                            'pe': 0, 'pb': 0, 'total_mv': 0, 'circ_mv': 0,
                        })
                else:
                    # 没有实时数据源，填充默认值
                    item.update({
                        'price': 0, 'change': 0, 'pct_change': 0,
                        'volume': 0, 'amount': 0, 'amplitude': 0,
                        'turnover_rate': 0, 'volume_ratio': 1,
                        'pe': 0, 'pb': 0, 'total_mv': 0, 'circ_mv': 0,
                    })
                
                results.append(item)
            
            payload = {
                'count': len(results),
                'results': results
            }
            
            # 缓存30秒
            cache.set(cache_key, payload, timeout=30)
            
            return Response(payload)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class StrategyViewSet(viewsets.ViewSet):
    """策略管理API - 完整的CRUD操作"""
    
    permission_classes = [IsAuthenticated]
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.strategy_service = StrategyService()
    
    def list(self, request):
        """获取策略列表"""
        try:
            # 默认只显示当前用户的策略
            # 管理员可以通过show_all=true参数查看所有用户的策略
            show_all = request.query_params.get('show_all', 'false').lower() == 'true' and request.user.is_staff
            user_id = request.user.id
            status_filter = request.query_params.get('status')
            
            strategies = self.strategy_service.list_strategies(user_id, status_filter, show_all)
            serializer = StrategySerializer(strategies, many=True)
            return Response({
                'count': len(strategies),
                'results': serializer.data
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def create(self, request):
        """创建策略"""
        try:
            serializer = StrategySerializer(data=request.data)
            if serializer.is_valid():
                strategy = self.strategy_service.create_strategy(
                    request.user.id,
                    serializer.validated_data
                )
                return Response(
                    StrategySerializer(strategy).data,
                    status=status.HTTP_201_CREATED
                )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, pk=None):
        """获取策略详情"""
        try:
            strategy = self.strategy_service.get_strategy(int(pk))
            if strategy:
                serializer = StrategySerializer(strategy)
                return Response(serializer.data)
            return Response({'error': '策略不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def update(self, request, pk=None):
        """更新策略"""
        try:
            strategy = self.strategy_service.update_strategy(int(pk), request.data)
            if strategy:
                serializer = StrategySerializer(strategy)
                return Response(serializer.data)
            return Response({'error': '策略不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def partial_update(self, request, pk=None):
        """部分更新策略"""
        return self.update(request, pk)
    
    def destroy(self, request, pk=None):
        """删除策略"""
        try:
            self.strategy_service.delete_strategy(int(pk))
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        """激活策略"""
        try:
            strategy = self.strategy_service.update_strategy(int(pk), {'status': 'active'})
            if strategy:
                return Response(StrategySerializer(strategy).data)
            return Response({'error': '策略不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        """停用策略"""
        try:
            strategy = self.strategy_service.update_strategy(int(pk), {'status': 'inactive'})
            if strategy:
                return Response(StrategySerializer(strategy).data)
            return Response({'error': '策略不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class BacktestViewSet(viewsets.ViewSet):
    """回测管理API - 完整功能"""
    
    permission_classes = [IsAuthenticated]
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.backtest_service = BacktestService()
    
    def list(self, request):
        """获取回测列表"""
        try:
            # 默认只显示当前用户的回测
            show_all = request.query_params.get('show_all', 'false').lower() == 'true' and request.user.is_staff
            strategy_id = request.query_params.get('strategy_id')
            backtests = self.backtest_service.list_backtests(
                user_id=request.user.id,
                strategy_id=int(strategy_id) if strategy_id else None,
                show_all=show_all
            )
            serializer = BacktestRecordSerializer(backtests, many=True)
            return Response({
                'count': len(backtests),
                'results': serializer.data
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def create(self, request):
        """创建回测任务"""
        try:
            serializer = BacktestCreateSerializer(data=request.data)
            if serializer.is_valid():
                data = serializer.validated_data
                result = self.backtest_service.create_backtest(request.user.id, data)
                return Response(result, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except ValueError as e:
            # 常见：策略类型不支持、参数不合法等
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, pk=None):
        """获取回测详情"""
        try:
            backtest = self.backtest_service.get_backtest(int(pk))
            if backtest:
                serializer = BacktestRecordSerializer(backtest)
                return Response(serializer.data)
            return Response({'error': '回测记录不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def trades(self, request, pk=None):
        """获取回测交易记录"""
        # TODO: 实现获取具体回测的交易记录
        return Response({'trades': []})


class OrderViewSet(viewsets.ViewSet):
    """订单管理API - 完整功能"""
    
    permission_classes = [IsAuthenticated]
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.trading_service = TradingService()
    
    def list(self, request):
        """获取订单列表"""
        try:
            strategy_id = request.query_params.get('strategy_id')
            status_filter = request.query_params.get('status')
            
            orders = self.trading_service.list_orders(
                int(strategy_id) if strategy_id else None,
                status_filter
            )
            serializer = TradeOrderSerializer(orders, many=True)
            return Response({
                'count': len(orders),
                'results': serializer.data
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def create(self, request):
        """创建订单"""
        try:
            serializer = TradeOrderSerializer(data=request.data)
            if serializer.is_valid():
                data = serializer.validated_data
                strategy_id = data.pop('strategy_id')
                order = self.trading_service.create_order(strategy_id, data)
                
                if 'error' in order:
                    return Response(order, status=status.HTTP_400_BAD_REQUEST)
                
                return Response(
                    TradeOrderSerializer(order).data,
                    status=status.HTTP_201_CREATED
                )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, pk=None):
        """获取订单详情"""
        try:
            order = self.trading_service.get_order(int(pk))
            if order:
                serializer = TradeOrderSerializer(order)
                return Response(serializer.data)
            return Response({'error': '订单不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PositionViewSet(viewsets.ViewSet):
    """持仓管理API - 完整功能"""
    
    permission_classes = [IsAuthenticated]
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.trading_service = TradingService()
    
    def list(self, request):
        """获取持仓列表"""
        try:
            strategy_id = request.query_params.get('strategy_id', 1)  # 默认策略1
            positions = self.trading_service.get_positions(int(strategy_id))
            serializer = PositionSerializer(positions, many=True)
            return Response({
                'count': len(positions),
                'results': serializer.data
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def summary(self, request):
        """获取持仓汇总"""
        try:
            strategy_id = request.query_params.get('strategy_id', 1)
            summary = self.trading_service.get_position_summary(int(strategy_id))
            return Response(summary)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PerformanceViewSet(viewsets.ViewSet):
    """绩效管理API"""
    
    permission_classes = [IsAuthenticated]
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.performance_service = PerformanceService()
    
    @action(detail=False, methods=['get'])
    def history(self, request):
        """获取绩效历史"""
        try:
            strategy_id = int(request.query_params.get('strategy_id', 1))
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')
            
            if start_date:
                start_date = datetime.strptime(start_date, '%Y-%m-%d')
            if end_date:
                end_date = datetime.strptime(end_date, '%Y-%m-%d')
            
            history = self.performance_service.get_performance_history(
                strategy_id, start_date, end_date
            )
            serializer = PerformanceMetricsSerializer(history, many=True)
            return Response({
                'count': len(history),
                'results': serializer.data
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def summary(self, request):
        """获取策略绩效汇总"""
        try:
            strategy_id = int(request.query_params.get('strategy_id', 1))
            summary = self.performance_service.get_strategy_summary(strategy_id)
            return Response(summary)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DashboardViewSet(viewsets.ViewSet):
    """仪表盘API"""
    
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """获取用户仪表盘统计数据"""
        try:
            from .services import StrategyService, PerformanceService, TradingService
            from datetime import datetime, timedelta
            
            user_id = request.user.id
            strategy_service = StrategyService()
            
            # 获取用户的策略
            strategies = strategy_service.list_strategies(user_id=user_id)
            
            # 策略总数
            total_strategies = len(strategies)
            
            # 活跃策略数
            active_strategies = len([s for s in strategies if s.get('status') == 'active'])
            
            # 计算总资产和收益（从策略汇总）
            total_value = 0
            total_initial = 0
            for strategy in strategies:
                if strategy.get('current_value'):
                    total_value += float(strategy.get('current_value', 0))
                if strategy.get('initial_cash'):
                    total_initial += float(strategy.get('initial_cash', 0))
            
            # 总收益率
            total_return = ((total_value - total_initial) / total_initial * 100) if total_initial > 0 else 0
            
            # 今日盈亏（简化处理，实际应从绩效表查询）
            today_profit = 0
            
            # 今日交易次数（从订单表查询）
            trading_service = TradingService()
            today_str = datetime.now().strftime('%Y-%m-%d')
            # 简化处理，返回0
            today_trades = 0
            
            return Response({
                'total_strategies': total_strategies,
                'active_strategies': active_strategies,
                'total_value': round(total_value, 2),
                'total_return': round(total_return, 2),
                'today_profit': round(today_profit, 2),
                'today_trades': today_trades
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class MonitorViewSet(viewsets.ViewSet):
    """监控API"""
    
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def system(self, request):
        """获取系统状态"""
        try:
            monitor = SystemMonitor()
            metrics = monitor.collect_metrics()
            
            return Response({
                'cpu_percent': metrics['cpu']['percent'],
                'cpu_count': metrics['cpu']['count'],
                'memory_percent': metrics['memory']['percent'],
                'memory_used_gb': metrics['memory']['used'] / (1024**3),  # Convert to GB
                'memory_total_gb': metrics['memory']['total'] / (1024**3), # Convert to GB
                'disk_percent': metrics['disk']['percent'],
                'disk_used_gb': metrics['disk']['used'] / (1024**3),     # Convert to GB
                'disk_total_gb': metrics['disk']['total'] / (1024**3)    # Convert to GB
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def strategies(self, request):
        """获取策略状态"""
        try:
            strategy_service = StrategyService()
            strategies = strategy_service.list_strategies(status='active')
            return Response({
                'count': len(strategies),
                'strategies': strategies
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def alerts(self, request):
        """获取告警列表"""
        try:
            monitor = SystemMonitor()
            alerts = monitor.get_alerts()
            
            serializer = AlertRecordSerializer(alerts, many=True)
            return Response({
                'count': len(alerts),
                'alerts': serializer.data
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def rankings(self, request):
        """市场排行榜 - 真实数据"""
        from django.db import connection
        
        try:
            with connection.cursor() as cursor:
                # 涨幅榜 Top 50
                cursor.execute("""
                    SELECT ts_code, name, close AS price, pct_change, volume, amount
                    FROM stock_realtime
                    WHERE DATE(updated_at) = CURDATE() AND pct_change IS NOT NULL
                    ORDER BY pct_change DESC
                    LIMIT 50
                """)
                gainers = [
                    {
                        'code': row[0],
                        'name': row[1],
                        'price': float(row[2]) if row[2] else 0,
                        'change': float(row[3]) if row[3] else 0,
                        'volume': int(row[4]) if row[4] else 0,
                        'amount': float(row[5]) if row[5] else 0
                    }
                    for row in cursor.fetchall()
                ]
                
                # 跌幅榜 Top 50
                cursor.execute("""
                    SELECT ts_code, name, close AS price, pct_change, volume, amount
                    FROM stock_realtime
                    WHERE DATE(updated_at) = CURDATE() AND pct_change IS NOT NULL
                    ORDER BY pct_change ASC
                    LIMIT 50
                """)
                losers = [
                    {
                        'code': row[0],
                        'name': row[1],
                        'price': float(row[2]) if row[2] else 0,
                        'change': float(row[3]) if row[3] else 0,
                        'volume': int(row[4]) if row[4] else 0,
                        'amount': float(row[5]) if row[5] else 0
                    }
                    for row in cursor.fetchall()
                ]
                
                # 成交额榜 Top 50
                cursor.execute("""
                    SELECT ts_code, name, close AS price, pct_change, volume, amount
                    FROM stock_realtime
                    WHERE DATE(updated_at) = CURDATE() AND amount IS NOT NULL
                    ORDER BY amount DESC
                    LIMIT 50
                """)
                volume_leaders = [
                    {
                        'code': row[0],
                        'name': row[1],
                        'price': float(row[2]) if row[2] else 0,
                        'change': float(row[3]) if row[3] else 0,
                        'volume': int(row[4]) if row[4] else 0,
                        'amount': float(row[5]) if row[5] else 0
                    }
                    for row in cursor.fetchall()
                ]
                
                # 换手率榜 Top 50
                cursor.execute("""
                    SELECT sr.ts_code, sr.name, sr.close AS price, sr.pct_change, sr.volume, sr.amount,
                           (sr.volume / NULLIF(sb.total_share, 0) * 100) AS turnover_rate
                    FROM stock_realtime sr
                    LEFT JOIN stock_basic sb ON sr.ts_code = sb.ts_code
                    WHERE DATE(sr.updated_at) = CURDATE() 
                      AND sr.volume IS NOT NULL 
                      AND sb.total_share IS NOT NULL
                      AND sb.total_share > 0
                    ORDER BY turnover_rate DESC
                    LIMIT 50
                """)
                turnover_leaders = [
                    {
                        'code': row[0],
                        'name': row[1],
                        'price': float(row[2]) if row[2] else 0,
                        'change': float(row[3]) if row[3] else 0,
                        'volume': int(row[4]) if row[4] else 0,
                        'amount': float(row[5]) if row[5] else 0,
                        'turnover_rate': float(row[6]) if row[6] else 0
                    }
                    for row in cursor.fetchall()
                ]
            
            return Response({
                'gainers': gainers,
                'losers': losers,
                'volume_leaders': volume_leaders,
                'turnover_leaders': turnover_leaders
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ChartViewSet(viewsets.ViewSet):
    """图表数据API"""
    
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def candlestick(self, request):
        """获取K线图数据"""
        try:
            ts_code = request.query_params.get('ts_code')
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')
            period = request.query_params.get('period', 'daily')
            
            if not ts_code:
                return Response({'error': '缺少ts_code参数'}, status=status.HTTP_400_BAD_REQUEST)

            cache_key = f"chart:candlestick:{ts_code}:{period}:{start_date or ''}:{end_date or ''}"
            cached = cache.get(cache_key)
            if cached:
                return Response(cached)
            
            if period == 'weekly':
                data = data_manager.get_stock_weekly(ts_code, start_date, end_date)
            elif period == 'monthly':
                data = data_manager.get_stock_monthly(ts_code, start_date, end_date)
            else:
                data = data_manager.get_stock_daily(ts_code, start_date, end_date)
                
            candlestick_data = chart_service.prepare_candlestick_data(data)

            payload = {
                'ts_code': ts_code,
                'period': period,
                'start_date': start_date,
                'end_date': end_date,
                'count': len(candlestick_data),
                'data': candlestick_data
            }
            # 日K/周K/月K属于准静态数据，可以缓存更久
            cache.set(cache_key, payload, timeout=3600)
            
            return Response(payload)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['get'])
    def intraday(self, request):
        """获取分钟级分时数据（缓存优先）"""
        try:
            ts_code = request.query_params.get('ts_code')
            trade_date = request.query_params.get('trade_date')
            period = request.query_params.get('period', '1')

            if not ts_code:
                return Response({'error': '缺少ts_code参数'}, status=status.HTTP_400_BAD_REQUEST)

            # 获取分时数据（缓存优先，后台异步更新）
            df = data_manager.get_stock_intraday(ts_code, trade_date=trade_date, period=period)
            
            if df is None or df.empty:
                return Response({
                    'error': '暂无分时数据',
                    'message': '请稍后刷新或重新点击',
                    'ts_code': ts_code,
                    'trade_date': trade_date
                }, status=status.HTTP_404_NOT_FOUND)
            
            # 检查是否为历史数据
            is_historical = False
            actual_date = trade_date
            
            if not df.empty:
                if 'is_historical' in df.columns:
                    is_historical = bool(df['is_historical'].iloc[0])
                if 'actual_date' in df.columns and is_historical:
                    actual_date = str(df['actual_date'].iloc[0])

            # 构建响应数据（用values直接转换，极致性能）
            import numpy as np
            
            # 确保必要字段存在
            required_cols = ['time', 'price', 'avg_price', 'volume', 'amount']
            for col in required_cols:
                if col not in df.columns:
                    df[col] = 0
            
            # 处理时间格式（向量化）
            df['time'] = df['time'].astype(str).str[11:16]
            
            # 填充NaN/Inf
            df[['price', 'avg_price', 'volume', 'amount']] = df[['price', 'avg_price', 'volume', 'amount']].replace([np.inf, -np.inf], 0).fillna(0)
            
            # 直接转换为records（最快）
            records = df[required_cols].to_dict('records')

            payload = {
                'ts_code': ts_code,
                'trade_date': trade_date,
                'actual_date': str(actual_date) if is_historical else trade_date,
                'is_historical': bool(is_historical),
                'period': period,
                'count': len(records),
                'data': records,
            }
            
            # 如果是历史数据，添加提示信息
            if is_historical:
                payload['message'] = f'当前非交易时间，展示 {actual_date} 的分时数据'

            return Response(payload)
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return Response({
                'error': '获取分时数据失败',
                'detail': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def equity_curve(self, request):
        """获取权益曲线"""
        try:
            strategy_id = int(request.query_params.get('strategy_id', 1))
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')
            
            performance_service = PerformanceService()
            
            if start_date:
                start_date = datetime.strptime(start_date, '%Y-%m-%d')
            if end_date:
                end_date = datetime.strptime(end_date, '%Y-%m-%d')
            
            history = performance_service.get_performance_history(
                strategy_id, start_date, end_date
            )
            
            import pandas as pd
            df = pd.DataFrame(history)
            equity_data = chart_service.prepare_equity_curve(df)
            
            return Response(equity_data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def drawdown(self, request):
        """获取回撤图"""
        try:
            strategy_id = int(request.query_params.get('strategy_id', 1))
            
            performance_service = PerformanceService()
            history = performance_service.get_performance_history(strategy_id)
            
            import pandas as pd
            df = pd.DataFrame(history)
            drawdown_data = chart_service.prepare_drawdown_chart(df)
            
            return Response(drawdown_data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def position_distribution(self, request):
        """获取持仓分布"""
        try:
            strategy_id = int(request.query_params.get('strategy_id', 1))
            
            trading_service = TradingService()
            positions = trading_service.get_positions(strategy_id)
            
            distribution_data = chart_service.prepare_position_distribution(positions)
            
            return Response(distribution_data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class OptimizationViewSet(viewsets.ViewSet):
    """参数优化API"""
    
    permission_classes = [IsAuthenticated]
    
    def create(self, request):
        """创建参数优化任务"""
        try:
            serializer = OptimizationRequestSerializer(data=request.data)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
            data = serializer.validated_data
            
            # 获取股票数据
            stock_data = {}
            for ts_code in data['ts_codes']:
                df = data_manager.get_stock_daily(
                    ts_code,
                    data['start_date'].strftime('%Y%m%d'),
                    data['end_date'].strftime('%Y%m%d')
                )
                if df is not None and not df.empty:
                    stock_data[ts_code] = df
            
            if not stock_data:
                return Response(
                    {'error': '无法获取股票数据'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # 运行优化
            result = optimize_strategy_parameters(
                strategy_type=data['strategy_type'],
                data=stock_data,
                start_date=data['start_date'].strftime('%Y%m%d'),
                end_date=data['end_date'].strftime('%Y%m%d'),
                parameter_ranges=data['parameter_ranges'],
                method=data['optimization_method'],
                initial_cash=float(data['initial_cash']),
                optimization_target=data['optimization_target']
            )
            
            return Response({
                'status': 'completed',
                'best_parameters': result['best_parameters'],
                'best_fitness': result['best_fitness'],
                'best_metrics': result['best_metrics'],
                'total_evaluations': result.get('total_evaluations', result.get('total_combinations', 0))
            })
            
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UserManagementViewSet(viewsets.ViewSet):
    """用户管理API - 仅管理员可访问"""
    
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def list(self, request):
        """获取用户列表"""
        try:
            users = User.objects.all().order_by('-date_joined')
            users_data = []
            
            for user in users:
                users_data.append({
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'is_staff': user.is_staff,
                    'is_active': user.is_active,
                    'is_superuser': user.is_superuser,
                    'date_joined': user.date_joined.strftime('%Y-%m-%d %H:%M:%S'),
                    'last_login': user.last_login.strftime('%Y-%m-%d %H:%M:%S') if user.last_login else '未登录'
                })
            
            return Response({
                'count': len(users_data),
                'results': users_data
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def create(self, request):
        """创建用户"""
        try:
            username = request.data.get('username')
            password = request.data.get('password')
            email = request.data.get('email', '')
            is_staff = request.data.get('is_staff', False)
            
            if not username or not password:
                return Response(
                    {'error': '用户名和密码不能为空'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if User.objects.filter(username=username).exists():
                return Response(
                    {'error': '用户名已存在'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            user = User.objects.create_user(
                username=username,
                password=password,
                email=email,
                is_staff=is_staff
            )
            
            return Response({
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'is_staff': user.is_staff,
                'is_active': user.is_active
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def update(self, request, pk=None):
        """更新用户信息"""
        try:
            user = User.objects.get(pk=pk)
            
            if 'email' in request.data:
                user.email = request.data['email']
            if 'is_staff' in request.data:
                user.is_staff = request.data['is_staff']
            if 'is_active' in request.data:
                user.is_active = request.data['is_active']
            
            user.save()
            
            return Response({
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'is_staff': user.is_staff,
                'is_active': user.is_active
            })
        except User.DoesNotExist:
            return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def destroy(self, request, pk=None):
        """删除用户（软删除）"""
        try:
            user = User.objects.get(pk=pk)
            
            # 不允许删除自己
            if user.id == request.user.id:
                return Response(
                    {'error': '不能删除自己'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # 软删除：设置为非活跃状态
            user.is_active = False
            user.save()
            
            return Response({'message': '用户已禁用'})
        except User.DoesNotExist:
            return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def reset_password(self, request, pk=None):
        """重置用户密码"""
        try:
            user = User.objects.get(pk=pk)
            new_password = request.data.get('new_password')
            
            if not new_password:
                return Response(
                    {'error': '新密码不能为空'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            user.set_password(new_password)
            user.save()
            
            return Response({'message': '密码重置成功'})
        except User.DoesNotExist:
            return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DataManagementViewSet(viewsets.ViewSet):
    """数据管理 API - 仅管理员可访问"""
    
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """获取数据统计"""
        try:
            from django.db import connection
            
            with connection.cursor() as cursor:
                # 统计股票总数
                cursor.execute("SELECT COUNT(*) FROM stock_basic")
                row = cursor.fetchone()
                total_stocks = row[0] if row else 0
                
                # 统计日线数据量
                cursor.execute("SELECT COUNT(*) FROM stock_daily")
                row = cursor.fetchone()
                total_daily = row[0] if row else 0
                
                # 统计实时行情
                cursor.execute("SELECT COUNT(*) FROM stock_realtime WHERE DATE(updated_at) = CURDATE()")
                row = cursor.fetchone()
                total_realtime = row[0] if row else 0
                
                # 统计分时数据
                cursor.execute("SELECT COUNT(*) FROM stock_intraday")
                row = cursor.fetchone()
                total_intraday = row[0] if row else 0
            
            return Response({
                'total_stocks': total_stocks,
                'total_daily': total_daily,
                'total_realtime': total_realtime,
                'total_intraday': total_intraday
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def datasources(self, request):
        """获取数据源状态"""
        sources = []
        
        # 测试新浪财经
        try:
            from src.data_sources.sina_client import SinaFinanceClient
            sina = SinaFinanceClient()
            test = sina.get_realtime_quotes(['000001.SZ'])
            sina_available = not test.empty
        except:
            sina_available = False
        
        sources.append({
            'id': 'sina',
            'name': '新浪财经',
            'type': '实时行情',
            'features': '批量≤100只，约3秒延迟',
            'limit': '无限制',
            'available': sina_available
        })
        
        # 测试 Baostock
        try:
            import baostock as bs
            result = bs.login()
            baostock_available = (result.error_code == '0')
            bs.logout()
        except:
            baostock_available = False
        
        sources.append({
            'id': 'baostock',
            'name': 'Baostock',
            'type': '历史数据',
            'features': '日线、财务、复权',
            'limit': '无限制',
            'available': baostock_available
        })
        
        # 其他数据源
        sources.extend([
            {'id': 'tushare', 'name': 'Tushare', 'type': '综合', 'features': '积分制', 'limit': '200次/分钟', 'available': True},
            {'id': 'akshare', 'name': 'AkShare', 'type': '综合', 'features': '开源免费', 'limit': '无限制', 'available': True},
            {'id': 'itick', 'name': 'iTick', 'type': '实时高频', 'features': 'WebSocket毫秒级', 'limit': '免费基础', 'available': False},
            {'id': 'gm', 'name': '掘金量化', 'type': '分钟线', 'features': '回测实盘', 'limit': '100条/日', 'available': False}
        ])
        
        return Response({'sources': sources})
    
    @action(detail=False, methods=['post'])
    def manual_update(self, request):
        """手动更新数据"""
        data_type = request.data.get('type')
        source = request.data.get('source', 'auto')
        stocks = request.data.get('stocks', '')
        
        # 解析股票代码
        stock_codes = [s.strip() for s in stocks.split(',') if s.strip()] if stocks else []
        
        try:
            count = 0
            
            if data_type == 'stock_list':
                # 更新股票列表
                df = data_manager.get_stock_list()
                count = len(df) if df is not None else 0
            
            elif data_type == 'stock_realtime':
                # 更新实时行情
                if source == 'sina' or source == 'auto':
                    from src.data_sources.sina_client import SinaFinanceClient
                    from src.data.data_persistence import DataPersistence
                    
                    sina = SinaFinanceClient()
                    persistence = DataPersistence()
                    
                    if not stock_codes:
                        # 获取所有股票代码
                        stock_codes = persistence.get_all_stock_codes()[:300]  # 限制300只
                    
                    if stock_codes:
                        quotes = sina.get_batch_realtime_quotes(stock_codes)
                        if not quotes.empty:
                            persistence.save_realtime_data(quotes)
                            count = len(quotes)
            
            elif data_type == 'stock_daily':
                # 更新历史日线
                from src.data_sources.baostock_client import BaostockClient
                from datetime import datetime, timedelta
                
                if not stock_codes:
                    # 默认更新前100只
                    stocks_df = data_manager.get_stock_list()
                    if stocks_df is not None:
                        stock_codes = stocks_df['ts_code'].tolist()[:100]
                
                today = datetime.now().strftime('%Y-%m-%d')
                week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
                
                with BaostockClient() as bs_client:
                    for code in stock_codes:
                        try:
                            daily = bs_client.get_daily_data(code, week_ago, today)
                            if not daily.empty:
                                count += len(daily)
                        except:
                            pass
            
            elif data_type == 'stock_intraday':
                # 更新分时数据
                if not stock_codes:
                    stock_codes = ['000001.SZ', '600000.SH']  # 默认几只示例股票
                
                for code in stock_codes:
                    try:
                        intraday = data_manager.get_stock_intraday(code)
                        if intraday is not None and not intraday.empty:
                            count += len(intraday)
                    except:
                        pass
            
            return Response({'success': True, 'count': count})
        
        except Exception as e:
            return Response({'success': False, 'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def check_tables(self, request):
        """检查表结构"""
        try:
            from django.db import connection
            
            with connection.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                tables = [row[0] for row in cursor.fetchall()]
            
            required_tables = ['stock_basic', 'stock_daily', 'stock_realtime', 'stock_intraday']
            missing_tables = [t for t in required_tables if t not in tables]
            
            if missing_tables:
                message = f"缺少表: {', '.join(missing_tables)}。请运行数据库迁移脚本。"
            else:
                message = "所有数据表结构完整！"
            
            return Response({'message': message, 'tables': tables, 'missing': missing_tables})
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'])
    def optimize_tables(self, request):
        """优化数据库表"""
        try:
            from django.db import connection
            
            with connection.cursor() as cursor:
                tables = ['stock_basic', 'stock_daily', 'stock_realtime', 'stock_intraday']
                for table in tables:
                    try:
                        cursor.execute(f"OPTIMIZE TABLE {table}")
                    except:
                        pass
            
            return Response({'message': '数据库优化完成！'})
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'])
    def clean_old_data(self, request):
        """清理旧数据"""
        try:
            from django.db import connection
            
            with connection.cursor() as cursor:
                # 删除6个月前的分时数据
                cursor.execute("DELETE FROM stock_intraday WHERE trade_date < DATE_SUB(NOW(), INTERVAL 6 MONTH)")
                intraday_deleted = cursor.rowcount
                
                # 删防30天前的实时行情
                cursor.execute("DELETE FROM stock_realtime WHERE updated_at < DATE_SUB(NOW(), INTERVAL 30 DAY)")
                realtime_deleted = cursor.rowcount
            
            return Response({
                'message': f'清理完成！删除了 {intraday_deleted} 条分时数据和 {realtime_deleted} 条实时行情'
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
