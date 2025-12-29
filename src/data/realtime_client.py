"""
实时行情WebSocket客户端 - 接收实时股票行情
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import json
import asyncio
import websockets
from typing import Dict, List, Callable, Optional
from datetime import datetime
from threading import Thread
from queue import Queue
from src.utils.logger import get_logger

logger = get_logger(__name__)


class RealtimeClient:
    """
    实时行情WebSocket客户端
    
    支持订阅股票实时行情、逐笔成交、盘口数据等
    """
    
    def __init__(self, ws_url: str = "ws://localhost:8000/ws/realtime/"):
        """
        初始化
        
        Args:
            ws_url: WebSocket服务器地址
        """
        self.ws_url = ws_url
        self.websocket = None
        self.running = False
        self.subscribed_symbols = set()
        self.callbacks = {}
        self.message_queue = Queue()
        
    async def connect(self):
        """连接到WebSocket服务器"""
        try:
            self.websocket = await websockets.connect(self.ws_url)
            self.running = True
            logger.info(f"已连接到WebSocket服务器: {self.ws_url}")
            return True
        except Exception as e:
            logger.error(f"连接WebSocket失败: {e}")
            return False
    
    async def disconnect(self):
        """断开连接"""
        self.running = False
        if self.websocket:
            await self.websocket.close()
            logger.info("已断开WebSocket连接")
    
    async def subscribe(self, symbols: List[str], data_type: str = 'quote'):
        """
        订阅股票行情
        
        Args:
            symbols: 股票代码列表
            data_type: 数据类型 ('quote', 'tick', 'depth')
        """
        if not self.websocket:
            logger.error("未连接到WebSocket服务器")
            return False
        
        try:
            message = {
                'action': 'subscribe',
                'symbols': symbols,
                'type': data_type
            }
            await self.websocket.send(json.dumps(message))
            self.subscribed_symbols.update(symbols)
            logger.info(f"已订阅 {len(symbols)} 只股票: {symbols[:5]}...")
            return True
        except Exception as e:
            logger.error(f"订阅失败: {e}")
            return False
    
    async def unsubscribe(self, symbols: List[str]):
        """
        取消订阅
        
        Args:
            symbols: 股票代码列表
        """
        if not self.websocket:
            return False
        
        try:
            message = {
                'action': 'unsubscribe',
                'symbols': symbols
            }
            await self.websocket.send(json.dumps(message))
            self.subscribed_symbols -= set(symbols)
            logger.info(f"已取消订阅 {len(symbols)} 只股票")
            return True
        except Exception as e:
            logger.error(f"取消订阅失败: {e}")
            return False
    
    async def receive_messages(self):
        """接收消息的协程"""
        while self.running:
            try:
                if not self.websocket:
                    break
                
                message = await self.websocket.recv()
                data = json.loads(message)
                
                # 将消息放入队列
                self.message_queue.put(data)
                
                # 调用回调函数
                await self._handle_message(data)
                
            except websockets.exceptions.ConnectionClosed:
                logger.warning("WebSocket连接已关闭")
                break
            except Exception as e:
                logger.error(f"接收消息失败: {e}")
                await asyncio.sleep(1)
    
    async def _handle_message(self, data: Dict):
        """
        处理接收到的消息
        
        Args:
            data: 消息数据
        """
        msg_type = data.get('type')
        
        if msg_type in self.callbacks:
            for callback in self.callbacks[msg_type]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(data)
                    else:
                        callback(data)
                except Exception as e:
                    logger.error(f"回调函数执行失败: {e}")
    
    def register_callback(self, msg_type: str, callback: Callable):
        """
        注册回调函数
        
        Args:
            msg_type: 消息类型
            callback: 回调函数
        """
        if msg_type not in self.callbacks:
            self.callbacks[msg_type] = []
        self.callbacks[msg_type].append(callback)
        logger.info(f"注册回调函数: {msg_type}")
    
    def unregister_callback(self, msg_type: str, callback: Callable):
        """
        取消注册回调函数
        
        Args:
            msg_type: 消息类型
            callback: 回调函数
        """
        if msg_type in self.callbacks and callback in self.callbacks[msg_type]:
            self.callbacks[msg_type].remove(callback)
    
    async def send_command(self, command: Dict):
        """
        发送命令到服务器
        
        Args:
            command: 命令字典
        """
        if not self.websocket:
            logger.error("未连接到WebSocket服务器")
            return False
        
        try:
            await self.websocket.send(json.dumps(command))
            return True
        except Exception as e:
            logger.error(f"发送命令失败: {e}")
            return False
    
    def get_message(self, timeout: Optional[float] = None):
        """
        从队列获取消息
        
        Args:
            timeout: 超时时间（秒）
            
        Returns:
            消息数据或None
        """
        try:
            return self.message_queue.get(timeout=timeout)
        except:
            return None
    
    def get_subscribed_symbols(self) -> List[str]:
        """
        获取已订阅的股票列表
        
        Returns:
            股票代码列表
        """
        return list(self.subscribed_symbols)


class RealtimeDataHandler:
    """
    实时数据处理器
    
    处理和存储实时行情数据
    """
    
    def __init__(self):
        self.quote_data = {}  # 最新行情
        self.tick_data = {}   # 逐笔成交
        self.depth_data = {}  # 盘口数据
    
    def handle_quote(self, data: Dict):
        """
        处理行情数据
        
        Args:
            data: 行情数据
        """
        symbol = data.get('symbol')
        if symbol:
            self.quote_data[symbol] = {
                'price': data.get('price'),
                'volume': data.get('volume'),
                'timestamp': data.get('timestamp'),
                'change_pct': data.get('change_pct'),
                'high': data.get('high'),
                'low': data.get('low'),
                'open': data.get('open'),
            }
            logger.debug(f"更新行情: {symbol} - {data.get('price')}")
    
    def handle_tick(self, data: Dict):
        """
        处理逐笔成交数据
        
        Args:
            data: 成交数据
        """
        symbol = data.get('symbol')
        if symbol:
            if symbol not in self.tick_data:
                self.tick_data[symbol] = []
            
            self.tick_data[symbol].append({
                'price': data.get('price'),
                'volume': data.get('volume'),
                'timestamp': data.get('timestamp'),
                'direction': data.get('direction'),
            })
            
            # 保留最近1000笔
            if len(self.tick_data[symbol]) > 1000:
                self.tick_data[symbol] = self.tick_data[symbol][-1000:]
    
    def handle_depth(self, data: Dict):
        """
        处理盘口数据
        
        Args:
            data: 盘口数据
        """
        symbol = data.get('symbol')
        if symbol:
            self.depth_data[symbol] = {
                'bids': data.get('bids', []),  # 买盘 [(价格, 量)]
                'asks': data.get('asks', []),  # 卖盘 [(价格, 量)]
                'timestamp': data.get('timestamp'),
            }
    
    def get_latest_quote(self, symbol: str) -> Optional[Dict]:
        """
        获取最新行情
        
        Args:
            symbol: 股票代码
            
        Returns:
            行情数据
        """
        return self.quote_data.get(symbol)
    
    def get_tick_history(self, symbol: str, limit: int = 100) -> List[Dict]:
        """
        获取逐笔成交历史
        
        Args:
            symbol: 股票代码
            limit: 返回数量
            
        Returns:
            成交列表
        """
        ticks = self.tick_data.get(symbol, [])
        return ticks[-limit:]
    
    def get_depth(self, symbol: str) -> Optional[Dict]:
        """
        获取盘口数据
        
        Args:
            symbol: 股票代码
            
        Returns:
            盘口数据
        """
        return self.depth_data.get(symbol)
    
    def clear_data(self, symbol: Optional[str] = None):
        """
        清除数据
        
        Args:
            symbol: 股票代码，None表示清除所有
        """
        if symbol:
            self.quote_data.pop(symbol, None)
            self.tick_data.pop(symbol, None)
            self.depth_data.pop(symbol, None)
        else:
            self.quote_data.clear()
            self.tick_data.clear()
            self.depth_data.clear()


class RealtimeClientSync:
    """
    同步版本的实时行情客户端
    
    在单独线程中运行异步事件循环
    """
    
    def __init__(self, ws_url: str = "ws://localhost:8000/ws/realtime/"):
        self.client = RealtimeClient(ws_url)
        self.handler = RealtimeDataHandler()
        self.loop = None
        self.thread = None
        
        # 注册默认处理器
        self.client.register_callback('quote', self.handler.handle_quote)
        self.client.register_callback('tick', self.handler.handle_tick)
        self.client.register_callback('depth', self.handler.handle_depth)
    
    def start(self):
        """启动客户端"""
        self.thread = Thread(target=self._run_async_loop, daemon=True)
        self.thread.start()
        logger.info("实时行情客户端已启动")
    
    def _run_async_loop(self):
        """在线程中运行异步事件循环"""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        
        self.loop.run_until_complete(self.client.connect())
        self.loop.run_until_complete(self.client.receive_messages())
    
    def stop(self):
        """停止客户端"""
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self.client.disconnect(), 
                self.loop
            )
        logger.info("实时行情客户端已停止")
    
    def subscribe(self, symbols: List[str], data_type: str = 'quote'):
        """订阅股票"""
        if self.loop:
            asyncio.run_coroutine_threadsafe(
                self.client.subscribe(symbols, data_type),
                self.loop
            )
    
    def unsubscribe(self, symbols: List[str]):
        """取消订阅"""
        if self.loop:
            asyncio.run_coroutine_threadsafe(
                self.client.unsubscribe(symbols),
                self.loop
            )
    
    def get_latest_quote(self, symbol: str) -> Optional[Dict]:
        """获取最新行情"""
        return self.handler.get_latest_quote(symbol)
    
    def get_tick_history(self, symbol: str, limit: int = 100) -> List[Dict]:
        """获取逐笔成交历史"""
        return self.handler.get_tick_history(symbol, limit)
    
    def get_depth(self, symbol: str) -> Optional[Dict]:
        """获取盘口数据"""
        return self.handler.get_depth(symbol)


# 便捷函数
def create_realtime_client(ws_url: str = "ws://localhost:8000/ws/realtime/") -> RealtimeClientSync:
    """
    创建实时行情客户端
    
    Args:
        ws_url: WebSocket服务器地址
        
    Returns:
        同步客户端实例
    """
    return RealtimeClientSync(ws_url)


if __name__ == "__main__":
    # 测试代码
    print("实时行情客户端测试\n")
    
    # 创建客户端
    client = create_realtime_client()
    
    print("启动客户端...")
    client.start()
    
    # 等待连接
    import time
    time.sleep(2)
    
    # 订阅股票
    symbols = ['000001.SZ', '600000.SH']
    print(f"订阅股票: {symbols}")
    client.subscribe(symbols, 'quote')
    
    # 等待接收数据
    print("\n接收实时行情数据（10秒）...")
    time.sleep(10)
    
    # 获取最新行情
    for symbol in symbols:
        quote = client.get_latest_quote(symbol)
        if quote:
            print(f"{symbol}: {quote}")
        else:
            print(f"{symbol}: 暂无数据")
    
    # 停止客户端
    print("\n停止客户端...")
    client.stop()
