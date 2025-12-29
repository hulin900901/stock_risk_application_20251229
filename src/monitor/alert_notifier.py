"""
预警通知器
支持多种通知渠道：邮件、钉钉、企业微信等
"""

import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, List, Optional
from datetime import datetime

from src.utils.logger import logger


class AlertNotifier:
    """预警通知器基类"""
    
    def __init__(self, config: Dict = None):
        """
        初始化通知器
        
        Args:
            config: 配置信息
        """
        self.config = config or {}
        self.enabled = self.config.get('enabled', True)
    
    def send(self, title: str, message: str, level: str = 'info') -> bool:
        """
        发送通知
        
        Args:
            title: 标题
            message: 消息内容
            level: 级别 (info, warning, error, critical)
        
        Returns:
            bool: 是否发送成功
        """
        raise NotImplementedError


class EmailNotifier(AlertNotifier):
    """邮件通知器"""
    
    def __init__(self, config: Dict = None):
        """
        Args:
            config: 邮件配置
                - smtp_server: SMTP服务器
                - smtp_port: SMTP端口
                - sender: 发件人
                - password: 密码
                - receivers: 收件人列表
        """
        super().__init__(config)
        
        self.smtp_server = self.config.get('smtp_server', 'smtp.qq.com')
        self.smtp_port = self.config.get('smtp_port', 465)
        self.sender = self.config.get('sender')
        self.password = self.config.get('password')
        self.receivers = self.config.get('receivers', [])
    
    def send(self, title: str, message: str, level: str = 'info') -> bool:
        """发送邮件"""
        if not self.enabled or not self.sender or not self.receivers:
            logger.warning("邮件通知未配置或未启用")
            return False
        
        try:
            # 创建邮件
            msg = MIMEMultipart()
            msg['From'] = self.sender
            msg['To'] = ','.join(self.receivers)
            msg['Subject'] = f"[{level.upper()}] {title}"
            
            # 邮件正文
            body = f"""
            <html>
            <body>
                <h2>{title}</h2>
                <p><strong>级别:</strong> {level}</p>
                <p><strong>时间:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                <hr>
                <p>{message}</p>
            </body>
            </html>
            """
            
            msg.attach(MIMEText(body, 'html'))
            
            # 发送邮件
            with smtplib.SMTP_SSL(self.smtp_server, self.smtp_port) as server:
                server.login(self.sender, self.password)
                server.send_message(msg)
            
            logger.info(f"邮件通知发送成功: {title}")
            return True
            
        except Exception as e:
            logger.error(f"发送邮件失败: {e}")
            return False


class DingTalkNotifier(AlertNotifier):
    """钉钉通知器"""
    
    def __init__(self, config: Dict = None):
        """
        Args:
            config: 钉钉配置
                - webhook: Webhook地址
                - secret: 加签密钥(可选)
        """
        super().__init__(config)
        
        self.webhook = self.config.get('webhook')
        self.secret = self.config.get('secret')
    
    def send(self, title: str, message: str, level: str = 'info') -> bool:
        """发送钉钉通知"""
        if not self.enabled or not self.webhook:
            logger.warning("钉钉通知未配置或未启用")
            return False
        
        try:
            # 构造消息
            data = {
                "msgtype": "markdown",
                "markdown": {
                    "title": title,
                    "text": f"### {title}\n\n"
                           f"**级别:** {level}\n\n"
                           f"**时间:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                           f"---\n\n"
                           f"{message}"
                }
            }
            
            # 发送请求
            response = requests.post(self.webhook, json=data, timeout=5)
            result = response.json()
            
            if result.get('errcode') == 0:
                logger.info(f"钉钉通知发送成功: {title}")
                return True
            else:
                logger.error(f"钉钉通知发送失败: {result.get('errmsg')}")
                return False
                
        except Exception as e:
            logger.error(f"发送钉钉通知失败: {e}")
            return False


class WeChatWorkNotifier(AlertNotifier):
    """企业微信通知器"""
    
    def __init__(self, config: Dict = None):
        """
        Args:
            config: 企业微信配置
                - webhook: Webhook地址
        """
        super().__init__(config)
        
        self.webhook = self.config.get('webhook')
    
    def send(self, title: str, message: str, level: str = 'info') -> bool:
        """发送企业微信通知"""
        if not self.enabled or not self.webhook:
            logger.warning("企业微信通知未配置或未启用")
            return False
        
        try:
            # 构造消息
            data = {
                "msgtype": "markdown",
                "markdown": {
                    "content": f"### {title}\n"
                              f">**级别:** <font color=\"warning\">{level}</font>\n"
                              f">**时间:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                              f"\n{message}"
                }
            }
            
            # 发送请求
            response = requests.post(self.webhook, json=data, timeout=5)
            result = response.json()
            
            if result.get('errcode') == 0:
                logger.info(f"企业微信通知发送成功: {title}")
                return True
            else:
                logger.error(f"企业微信通知发送失败: {result.get('errmsg')}")
                return False
                
        except Exception as e:
            logger.error(f"发送企业微信通知失败: {e}")
            return False


class MultiChannelNotifier:
    """多渠道通知器"""
    
    def __init__(self, config: Dict = None):
        """
        初始化多渠道通知器
        
        Args:
            config: 配置
                - email: 邮件配置
                - dingtalk: 钉钉配置
                - wechat_work: 企业微信配置
        """
        self.config = config or {}
        
        # 初始化各通知渠道
        self.notifiers = []
        
        if 'email' in self.config:
            self.notifiers.append(EmailNotifier(self.config['email']))
        
        if 'dingtalk' in self.config:
            self.notifiers.append(DingTalkNotifier(self.config['dingtalk']))
        
        if 'wechat_work' in self.config:
            self.notifiers.append(WeChatWorkNotifier(self.config['wechat_work']))
        
        logger.info(f"多渠道通知器初始化完成，支持{len(self.notifiers)}个渠道")
    
    def send(self, title: str, message: str, level: str = 'info', 
             channels: List[str] = None) -> Dict[str, bool]:
        """
        发送通知到多个渠道
        
        Args:
            title: 标题
            message: 消息内容
            level: 级别
            channels: 指定发送的渠道，None表示全部
        
        Returns:
            dict: {渠道名: 是否成功}
        """
        results = {}
        
        for notifier in self.notifiers:
            notifier_type = notifier.__class__.__name__
            
            # 如果指定了渠道，检查是否在列表中
            if channels and notifier_type not in channels:
                continue
            
            try:
                success = notifier.send(title, message, level)
                results[notifier_type] = success
            except Exception as e:
                logger.error(f"{notifier_type}发送失败: {e}")
                results[notifier_type] = False
        
        return results
    
    def send_alert(self, alert: Dict) -> Dict[str, bool]:
        """
        发送告警通知
        
        Args:
            alert: 告警信息
                - type: 类型
                - level: 级别
                - title: 标题
                - message: 消息
        
        Returns:
            dict: 发送结果
        """
        title = alert.get('title', alert.get('type', '系统告警'))
        message = alert.get('message', '')
        level = alert.get('level', 'info')
        
        return self.send(title, message, level)


__all__ = ['AlertNotifier', 'EmailNotifier', 'DingTalkNotifier', 
           'WeChatWorkNotifier', 'MultiChannelNotifier']
