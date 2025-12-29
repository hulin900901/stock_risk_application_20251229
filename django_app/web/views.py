from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test

# 首页不需要强制登录，方便查看
def dashboard(request):
    """系统仪表盘"""
    return render(request, 'web/dashboard.html', {
        'title': '仪表盘'
    })

@login_required
def stocks(request):
    """股票行情"""
    return render(request, 'web/stocks.html', {
        'title': '市场行情'
    })

@login_required
def strategies(request):
    """策略管理"""
    return render(request, 'web/strategies.html', {
        'title': '策略中心'
    })

@login_required
def backtest(request):
    """回测实验室"""
    return render(request, 'web/backtest.html', {
        'title': '回测实验室'
    })

@login_required
@user_passes_test(lambda u: u.is_staff)
def user_management(request):
    """用户管理 - 仅管理员可访问"""
    return render(request, 'web/user_management.html', {
        'title': '用户管理'
    })

@login_required
def positions(request):
    """持仓管理"""
    return render(request, 'web/positions.html', {
        'title': '持仓管理'
    })

@login_required
def rankings(request):
    """市场排行榜"""
    return render(request, 'web/rankings.html', {
        'title': '市场排行榜'
    })

@login_required
def orders(request):
    """订单管理"""
    return render(request, 'web/orders.html', {
        'title': '订单管理'
    })

@login_required
def stock_picker(request):
    """智能选股"""
    return render(request, 'web/stock_picker.html', {
        'title': '智能选股'
    })

@login_required
def favorites(request):
    """我的自选"""
    return render(request, 'web/favorites.html', {
        'title': '我的自选'
    })

@login_required
@user_passes_test(lambda u: u.is_staff)
def data_management(request):
    """数据管理中心 - 仅管理员可访问"""
    return render(request, 'web/data_management.html', {
        'title': '数据管理中心'
    })

# API接口 - 模拟数据
from django.http import JsonResponse
import random
from datetime import datetime, timedelta

@login_required
def api_dashboard_stats(request):
    """仪表板统计数据"""
    return JsonResponse({
        'positions': {
            'total_value': round(1000000 + random.random() * 500000, 2),
            'total_profit': round(-50000 + random.random() * 200000, 2),
            'profit_rate': round(-5 + random.random() * 25, 2),
            'distribution': [
                {'name': '股票A', 'value': round(random.random() * 300000, 2)},
                {'name': '股票B', 'value': round(random.random() * 250000, 2)},
                {'name': '股票C', 'value': round(random.random() * 200000, 2)},
                {'name': '股票D', 'value': round(random.random() * 150000, 2)},
                {'name': '其他', 'value': round(random.random() * 100000, 2)}
            ]
        },
        'strategies': [
            {'name': '布林线策略', 'profit': round(5 + random.random() * 20, 2), 'trades': random.randint(50, 200)},
            {'name': 'MACD策略', 'profit': round(-5 + random.random() * 30, 2), 'trades': random.randint(30, 150)},
            {'name': 'RSI策略', 'profit': round(-3 + random.random() * 25, 2), 'trades': random.randint(40, 180)},
            {'name': 'KDJ策略', 'profit': round(2 + random.random() * 18, 2), 'trades': random.randint(35, 160)},
            {'name': '网格交易策略', 'profit': round(8 + random.random() * 15, 2), 'trades': random.randint(60, 250)}
        ],
        'fund_flow': {
            'main_inflow': round(random.random() * 100000000, 0),
            'main_outflow': round(random.random() * 80000000, 0),
            'retail_inflow': round(random.random() * 50000000, 0),
            'retail_outflow': round(random.random() * 60000000, 0)
        },
        'sector_flow': [
            {'名称': '科技股', '流入': round(random.random() * 50000000, 0), '流出': round(random.random() * 40000000, 0)},
            {'名称': '金融股', '流入': round(random.random() * 40000000, 0), '流出': round(random.random() * 45000000, 0)},
            {'名称': '消费股', '流入': round(random.random() * 35000000, 0), '流出': round(random.random() * 30000000, 0)},
            {'名称': '医药股', '流入': round(random.random() * 30000000, 0), '流出': round(random.random() * 28000000, 0)},
            {'名称': '制造业', '流入': round(random.random() * 25000000, 0), '流出': round(random.random() * 27000000, 0)}
        ]
    })

@login_required
def api_positions_data(request):
    """持仓数据"""
    positions = []
    stocks = ['股票A', '股票B', '股票C', '股票D', '股票E']
    codes = ['600000.SH', '000001.SZ', '601318.SH', '000002.SZ', '600519.SH']
    
    for i, stock in enumerate(stocks):
        cost = round(10 + random.random() * 50, 2)
        current = cost * (0.9 + random.random() * 0.3)
        shares = random.randint(1000, 10000)
        positions.append({
            'code': codes[i],
            'name': stock,
            'shares': shares,
            'cost': cost,
            'current': round(current, 2),
            'profit': round((current - cost) * shares, 2),
            'profit_rate': round((current - cost) / cost * 100, 2),
            'market_value': round(current * shares, 2)
        })
    
    return JsonResponse({'positions': positions})

@login_required
def api_orders_data(request):
    """订单数据"""
    orders = []
    statuses = ['已成交', '已撤销', '部分成交', '已报']
    types = ['买入', '卖出']
    
    for i in range(20):
        order_time = datetime.now() - timedelta(days=random.randint(0, 30), hours=random.randint(0, 23))
        orders.append({
            'id': f'ORD{100000 + i}',
            'code': f'{600000 + random.randint(0, 999)}.SH',
            'name': f'股票{i+1}',
            'type': random.choice(types),
            'price': round(10 + random.random() * 50, 2),
            'amount': random.randint(100, 5000),
            'status': random.choice(statuses),
            'time': order_time.strftime('%Y-%m-%d %H:%M:%S')
        })
    
    return JsonResponse({'orders': orders})
