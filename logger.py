import logging
import uuid
from datetime import datetime
import os
from typing import Optional, Dict, Any


class Logger:
    """日志记录模块，负责记录连接事件和流量统计"""
    
    def __init__(self, log_file: Optional[str] = None, use_logcommon: bool = False):
        self.logger = logging.getLogger('rinetd')
        self.use_logcommon = use_logcommon
        self.sessions: Dict[str, Dict[str, Any]] = {}
        
        # 如果指定了日志文件，设置文件处理器
        if log_file:
            handler = logging.FileHandler(log_file)
            formatter = logging.Formatter('%(asctime)s\t%(levelname)s\t%(message)s')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
        
        # 确保至少有一个控制台处理器
        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter('%(asctime)s\t%(levelname)s\t%(message)s'))
        self.logger.addHandler(console)
        self.logger.setLevel(logging.INFO)
    
    # 添加直接的日志方法，转发到内部logger对象
    def debug(self, message):
        """记录调试信息"""
        self.logger.debug(message)
    
    def info(self, message):
        """记录一般信息"""
        self.logger.info(message)
    
    def warning(self, message):
        """记录警告信息"""
        self.logger.warning(message)
    
    def error(self, message):
        """记录错误信息"""
        self.logger.error(message)
    
    def critical(self, message):
        """记录严重错误信息"""
        self.logger.critical(message)
    
    def new_session(self, client_ip: str, client_port: int, bind_ip: str, bind_port: int, 
                    target_ip: str, target_port: int, protocol: str = "TCP") -> str:
        """创建新的连接会话并返回会话ID"""
        session_id = str(uuid.uuid4())
        timestamp = datetime.now()
        
        self.sessions[session_id] = {
            'client_ip': client_ip,
            'client_port': client_port,
            'bind_ip': bind_ip,
            'bind_port': bind_port,
            'target_ip': target_ip,
            'target_port': target_port,
            'protocol': protocol,
            'start_time': timestamp,
            'bytes_in': 0,
            'bytes_out': 0,
            'status': 'connecting'
        }
        
        if self.use_logcommon:
            self._log_common_format(session_id, 'CONNECT', '-')
        else:
            protocol = self.sessions[session_id]['protocol']
            self.logger.info(
                f"{protocol}连接 [{session_id}] 建立: {client_ip}:{client_port} -> "
                f"{bind_ip}:{bind_port} -> {target_ip}:{target_port}"
            )
        
        return session_id
    
    def connection_established(self, session_id: str):
        """记录连接已成功建立"""
        if session_id in self.sessions:
            self.sessions[session_id]['status'] = 'established'
            
            if self.use_logcommon:
                self._log_common_format(session_id, 'ESTABLISHED', '-')
            else:
                session = self.sessions[session_id]
                self.logger.info(
                    f"连接 [{session_id}] 已建立: {session['client_ip']}:{session['client_port']} -> "
                    f"{session['target_ip']}:{session['target_port']}"
                )
    
    def connection_closed(self, session_id: str, reason: str = 'closed'):
        """记录连接已关闭"""
        if session_id in self.sessions:
            session = self.sessions[session_id]
            session['status'] = 'closed'
            session['end_time'] = datetime.now()
            duration = (session['end_time'] - session['start_time']).total_seconds()
            
            if self.use_logcommon:
                self._log_common_format(
                    session_id, 'CLOSE', 
                    f"in={session['bytes_in']} out={session['bytes_out']} duration={duration:.2f}s"
                )
            else:
                self.logger.info(
                    f"连接 [{session_id}] 已关闭: {reason}, 持续时间={duration:.2f}秒, "
                    f"接收={session['bytes_in']}字节, 发送={session['bytes_out']}字节"
                )
            
            # 清理会话数据
            del self.sessions[session_id]
    
    def connection_error(self, session_id: str, error: str):
        """记录连接错误"""
        if session_id in self.sessions:
            session = self.sessions[session_id]
            session['status'] = 'error'
            session['error'] = error
            
            if self.use_logcommon:
                self._log_common_format(session_id, 'ERROR', error)
            else:
                self.logger.error(
                    f"连接 [{session_id}] 错误: {error}, "
                    f"{session['client_ip']}:{session['client_port']} -> "
                    f"{session['target_ip']}:{session['target_port']}"
                )
    
    def update_traffic(self, session_id: str, bytes_in: int = 0, bytes_out: int = 0):
        """更新流量统计"""
        if session_id in self.sessions:
            self.sessions[session_id]['bytes_in'] += bytes_in
            self.sessions[session_id]['bytes_out'] += bytes_out
    
    def _log_common_format(self, session_id: str, action: str, message: str):
        """使用类似Apache Common Log格式记录"""
        if session_id in self.sessions:
            session = self.sessions[session_id]
            timestamp = datetime.now().strftime('%d/%b/%Y:%H:%M:%S %z')
            log_line = (
                f"{session['client_ip']} - - [{timestamp}] "
                f"\"{action} {session['bind_ip']}:{session['bind_port']} "
                f"{session['target_ip']}:{session['target_port']}\" "
                f"- \"{message}\""
            )
            self.logger.info(log_line)


def setup_logger(log_file: Optional[str] = None, use_logcommon: bool = False) -> Logger:
    """设置并返回日志记录器"""
    return Logger(log_file, use_logcommon)