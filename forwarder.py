import asyncio
from typing import List, Dict, Set, Optional, Tuple, Any
import socket
import time
from config import ForwardRule
from access_control import AccessControl
from logger import Logger


class UDPForwarder(asyncio.DatagramProtocol):
    """UDP转发协议处理类"""
    
    def __init__(self, rule: ForwardRule, logger: Logger, access_control):
        self.rule = rule
        self.logger = logger
        self.access_control = access_control
        self.transport = None
        self.remote_transports = {}
        self.sessions = {}
        self.last_activity = {}  # 记录每个会话的最后活动时间
        self.timeout_task = None  # 超时检查任务
    
    def connection_made(self, transport):
        self.transport = transport
        
        # 启动超时检查任务
        if self.rule.protocol.lower() == 'udp':
            loop = asyncio.get_event_loop()
            self.timeout_task = loop.create_task(self._check_timeouts())
    
    def datagram_received(self, data, addr):
        client_ip, client_port = addr
        
        # 检查访问控制
        if not self.access_control.is_allowed(client_ip, self.rule):
            self.logger.logger.warning(f"UDP访问被拒绝: {client_ip}")
            return
        
        # 使用客户端地址作为会话标识
        addr_key = f"{client_ip}:{client_port}"
        
        # 更新最后活动时间
        self.last_activity[addr_key] = time.time()
        
        # 如果是新连接，创建会话并记录
        if addr_key not in self.sessions:
            session_id = self.logger.new_session(
                client_ip, client_port,
                self.rule.bind_ip, self.rule.bind_port,
                self.rule.target_ip, self.rule.target_port,
                protocol="UDP"
            )
            self.sessions[addr_key] = {
                "session_id": session_id,
                "remote_addr": None,
                "bytes_in": 0,
                "bytes_out": 0
            }
            self.logger.connection_established(session_id)
        
        session = self.sessions[addr_key]
        session_id = session["session_id"]
        
        # 更新流量统计
        session["bytes_in"] += len(data)
        self.logger.update_traffic(session_id, bytes_in=len(data))
        
        # 如果还没有到目标的传输，创建一个
        if addr_key not in self.remote_transports:
            loop = asyncio.get_event_loop()
            try:
                # 准备创建到目标的UDP传输
                transport_params = {
                    'remote_addr': (self.rule.target_ip, self.rule.target_port)
                }
                
                # 如果配置了源地址绑定，添加本地地址参数
                if self.rule.source_addr:
                    transport_params['local_addr'] = (self.rule.source_addr, 0)  # 端口0表示自动分配
                
                # 创建到目标的UDP传输
                remote_transport, protocol = loop.create_datagram_endpoint(
                    lambda: UDPClientProtocol(self, addr, session_id, self.logger),
                    **transport_params
                )
                self.remote_transports[addr_key] = remote_transport
                session["remote_addr"] = (self.rule.target_ip, self.rule.target_port)
            except Exception as e:
                self.logger.connection_error(session_id, f"无法连接到UDP目标: {e}")
                return
        
        # 发送数据到目标
        try:
            self.remote_transports[addr_key].sendto(data)
        except Exception as e:
            self.logger.connection_error(session_id, f"UDP发送错误: {e}")
    
    async def _check_timeouts(self):
        """检查并清理超时的UDP连接"""
        while True:
            try:
                # 每10秒检查一次超时
                await asyncio.sleep(10)
                
                current_time = time.time()
                timeout_keys = []
                
                # 获取超时时间，默认为60秒
                timeout_value = getattr(self.rule, 'timeout', 60)
                
                # 检查所有会话
                for addr_key, last_time in list(self.last_activity.items()):
                    # 如果超过配置的超时时间，标记为超时
                    if current_time - last_time > timeout_value:
                        timeout_keys.append(addr_key)
                
                # 清理超时的会话
                for addr_key in timeout_keys:
                    if addr_key in self.sessions:
                        session_id = self.sessions[addr_key]["session_id"]
                        self.logger.connection_closed(session_id, reason="UDP超时")
                    
                    # 关闭传输并清理资源
                    if addr_key in self.remote_transports:
                        self.remote_transports[addr_key].close()
                        del self.remote_transports[addr_key]
                    
                    if addr_key in self.sessions:
                        del self.sessions[addr_key]
                    
                    if addr_key in self.last_activity:
                        del self.last_activity[addr_key]
            
            except asyncio.CancelledError:
                # 任务被取消
                break
            except Exception as e:
                self.logger.logger.error(f"UDP超时检查错误: {e}")
    
    def error_received(self, exc):
        self.logger.logger.error(f"UDP转发错误: {exc}")
    
    def connection_lost(self, exc):
        # 取消超时检查任务
        if self.timeout_task:
            self.timeout_task.cancel()
        
        # 关闭所有远程传输
        for addr_key, transport in self.remote_transports.items():
            transport.close()
        
        # 记录所有会话关闭
        for addr_key, session in self.sessions.items():
            self.logger.connection_closed(session["session_id"])
        
        self.remote_transports.clear()
        self.sessions.clear()
        self.last_activity.clear()


class UDPClientProtocol(asyncio.DatagramProtocol):
    """处理从目标服务器返回的UDP数据"""
    
    def __init__(self, server_protocol, client_addr, session_id, logger):
        self.server_protocol = server_protocol
        self.client_addr = client_addr
        self.session_id = session_id
        self.logger = logger
        self.transport = None
    
    def connection_made(self, transport):
        self.transport = transport
    
    def datagram_received(self, data, addr):
        # 将数据发送回客户端
        try:
            self.server_protocol.transport.sendto(data, self.client_addr)
            
            # 获取客户端地址键
            addr_key = f"{self.client_addr[0]}:{self.client_addr[1]}"
            
            # 更新最后活动时间
            if addr_key in self.server_protocol.last_activity:
                self.server_protocol.last_activity[addr_key] = time.time()
            
            # 更新流量统计
            session = self.server_protocol.sessions.get(addr_key)
            if session:
                session["bytes_out"] += len(data)
                self.logger.update_traffic(self.session_id, bytes_out=len(data))
        except Exception as e:
            self.logger.connection_error(self.session_id, f"UDP返回数据错误: {e}")
    
    def error_received(self, exc):
        self.logger.connection_error(self.session_id, f"UDP客户端错误: {exc}")
    
    def connection_lost(self, exc):
        addr_key = f"{self.client_addr[0]}:{self.client_addr[1]}"
        
        # 如果连接丢失但不是因为超时清理，记录错误
        if addr_key in self.server_protocol.sessions and exc is not None:
            self.logger.connection_error(self.session_id, f"UDP目标连接丢失: {exc}")
            
            # 清理资源
            if addr_key in self.server_protocol.remote_transports:
                self.server_protocol.remote_transports[addr_key].close()
                del self.server_protocol.remote_transports[addr_key]
            
            if addr_key in self.server_protocol.sessions:
                self.logger.connection_closed(self.session_id, reason="连接丢失")
                del self.server_protocol.sessions[addr_key]
            
            if addr_key in self.server_protocol.last_activity:
                del self.server_protocol.last_activity[addr_key]


class Forwarder:
    """转发引擎，负责监听端口并转发连接"""
    
    def __init__(self, rules: List[ForwardRule], logger: Optional[Logger] = None):
        self.rules = rules
        self.logger = logger or Logger()
        self.access_control = AccessControl(logger)
        self.servers: List[Any] = []  # 可以是TCP服务器或UDP传输
        self.active_connections: Set[asyncio.Task] = set()
        self.running = False
    
    def update_rules(self, rules: List[ForwardRule]):
        """更新转发规则（用于热重载）"""
        self.rules = rules
        # 注意：这里只更新规则，不会重启已有的服务器
        # 完整的热重载需要关闭并重新创建服务器
    
    async def run(self):
        """启动所有转发规则的监听"""
        self.running = True
        loop = asyncio.get_event_loop()
        
        for rule in self.rules:
            try:
                if rule.protocol.lower() == "udp":
                    # 创建UDP转发器
                    transport_params = {
                        'local_addr': (rule.bind_ip, rule.bind_port)
                    }
                    
                    transport, protocol = await loop.create_datagram_endpoint(
                        lambda: UDPForwarder(rule, self.logger, self.access_control),
                        **transport_params
                    )
                    self.logger.logger.info(f"UDP监听 {rule.bind_ip}:{rule.bind_port} -> {rule.target_ip}:{rule.target_port}")
                    self.servers.append(transport)
                else:
                    # 创建TCP服务器
                    server = await asyncio.start_server(
                        lambda r, w, rule=rule: self._handle_client(r, w, rule),
                        rule.bind_ip, rule.bind_port
                    )
                    
                    for socket in server.sockets:
                        addr = socket.getsockname()
                        self.logger.logger.info(f"TCP监听 {addr[0]}:{addr[1]} -> {rule.target_ip}:{rule.target_port}")
                    
                    self.servers.append(server)
            except Exception as e:
                self.logger.logger.error(f"无法监听 {rule.bind_ip}:{rule.bind_port} ({rule.protocol}): {e}")
        
        if not self.servers:
            self.logger.logger.error("没有成功启动任何转发规则")
            return
        
        # 等待所有TCP服务器运行
        tcp_servers = [server for server in self.servers if isinstance(server, asyncio.Server)]
        if tcp_servers:
            await asyncio.gather(*(server.serve_forever() for server in tcp_servers))
        else:
            # 如果只有UDP转发器，需要保持程序运行
            while self.running:
                await asyncio.sleep(1)
    
    async def stop(self):
        """停止所有转发服务"""
        self.running = False
        
        # 关闭所有服务器和传输
        for server in self.servers:
            if isinstance(server, asyncio.Server):
                # TCP服务器
                server.close()
                await server.wait_closed()
            else:
                # UDP传输
                server.close()
        
        # 取消所有活动连接
        for task in self.active_connections:
            task.cancel()
        
        if self.active_connections:
            await asyncio.gather(*self.active_connections, return_exceptions=True)
        
        self.servers = []
        self.active_connections = set()
    
    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, rule: ForwardRule):
        """处理客户端连接"""
        # 获取客户端地址
        client_addr = writer.get_extra_info('peername')
        if not client_addr:
            writer.close()
            await writer.wait_closed()
            return
        
        client_ip, client_port = client_addr[:2]
        
        # 创建会话并记录
        session_id = self.logger.new_session(
            client_ip, client_port,
            rule.bind_ip, rule.bind_port,
            rule.target_ip, rule.target_port
        )
        
        # 检查访问控制
        if not self.access_control.is_allowed(client_ip, rule):
            self.logger.connection_error(session_id, f"访问被拒绝: {client_ip}")
            writer.close()
            await writer.wait_closed()
            return
        
        # 连接到目标服务器
        try:
            target_reader, target_writer = await asyncio.open_connection(
                rule.target_ip, rule.target_port
            )
            self.logger.connection_established(session_id)
        except Exception as e:
            self.logger.connection_error(session_id, f"无法连接到目标服务器: {e}")
            writer.close()
            await writer.wait_closed()
            return
        
        # 创建双向转发任务
        client_to_target = asyncio.create_task(
            self._forward_data(reader, target_writer, session_id, True)
        )
        target_to_client = asyncio.create_task(
            self._forward_data(target_reader, writer, session_id, False)
        )
        
        # 将任务添加到活动连接集合
        forward_task = asyncio.gather(client_to_target, target_to_client)
        self.active_connections.add(forward_task)
        
        try:
            # 等待任一方向的数据传输完成或出错
            await forward_task
        except asyncio.CancelledError:
            # 任务被取消（如服务停止）
            self.logger.connection_closed(session_id, "服务停止")
        except Exception as e:
            # 转发过程中出错
            self.logger.connection_error(session_id, f"转发错误: {e}")
        finally:
            # 关闭连接
            writer.close()
            target_writer.close()
            try:
                await writer.wait_closed()
                await target_writer.wait_closed()
            except Exception:
                pass
            
            # 从活动连接中移除
            self.active_connections.discard(forward_task)
            
            # 记录连接关闭
            self.logger.connection_closed(session_id)
    
    async def _forward_data(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, 
                           session_id: str, is_client_to_target: bool):
        """转发数据流"""
        bytes_count = 0
        buffer_size = 8192  # 可配置的缓冲区大小
        
        try:
            while self.running:
                data = await reader.read(buffer_size)
                if not data:
                    break
                
                writer.write(data)
                await writer.drain()
                
                bytes_count += len(data)
                
                # 更新流量统计
                if is_client_to_target:
                    self.logger.update_traffic(session_id, bytes_in=bytes_count)
                else:
                    self.logger.update_traffic(session_id, bytes_out=bytes_count)
        except Exception as e:
            self.logger.logger.debug(f"数据转发中断: {e}")
            raise
        
        return bytes_count