import unittest
import os
import sys
import asyncio
import socket
import threading
import time

# 添加父目录到路径，以便导入模块
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from config import ForwardRule
from forwarder import Forwarder
from logger import Logger


class TestForwarder(unittest.TestCase):
    """转发引擎模块的单元测试"""
    
    def setUp(self):
        self.logger = Logger()
        self.test_data = b"Hello, rinetd_py!"
        
        # 创建一个简单的回显服务器
        self.echo_server_port = self._find_free_port()
        self.echo_server_thread = threading.Thread(
            target=self._run_echo_server,
            args=(self.echo_server_port,)
        )
        self.echo_server_thread.daemon = True
        self.echo_server_thread.start()
        time.sleep(0.5)  # 等待服务器启动
    
    def _find_free_port(self):
        """找到一个可用的端口"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('127.0.0.1', 0))
            return s.getsockname()[1]
    
    def _run_echo_server(self, port):
        """运行一个简单的回显服务器"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        async def handle_echo(reader, writer):
            data = await reader.read(1024)
            writer.write(data)
            await writer.drain()
            writer.close()
            await writer.wait_closed()
        
        async def run_server():
            server = await asyncio.start_server(
                handle_echo, '127.0.0.1', port
            )
            async with server:
                await server.serve_forever()
        
        try:
            loop.run_until_complete(run_server())
        except Exception:
            pass
        finally:
            loop.close()
    
    def test_forwarder_setup(self):
        """测试转发器初始化"""
        rule = ForwardRule(
            bind_ip='127.0.0.1',
            bind_port=self._find_free_port(),
            target_ip='127.0.0.1',
            target_port=self.echo_server_port
        )
        
        forwarder = Forwarder([rule], self.logger)
        self.assertEqual(len(forwarder.rules), 1)
        self.assertEqual(forwarder.rules[0].bind_port, rule.bind_port)
        self.assertEqual(forwarder.rules[0].target_port, self.echo_server_port)
    
    def test_update_rules(self):
        """测试规则更新"""
        rule1 = ForwardRule(
            bind_ip='127.0.0.1',
            bind_port=self._find_free_port(),
            target_ip='127.0.0.1',
            target_port=self.echo_server_port
        )
        
        rule2 = ForwardRule(
            bind_ip='127.0.0.1',
            bind_port=self._find_free_port(),
            target_ip='127.0.0.1',
            target_port=self.echo_server_port
        )
        
        forwarder = Forwarder([rule1], self.logger)
        self.assertEqual(len(forwarder.rules), 1)
        
        # 更新规则
        forwarder.update_rules([rule1, rule2])
        self.assertEqual(len(forwarder.rules), 2)


if __name__ == '__main__':
    unittest.main()