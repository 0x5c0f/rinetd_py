import unittest
import os
import sys
import tempfile

# 添加父目录到路径，以便导入模块
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from config import load_config, parse_line, ForwardRule


class TestConfig(unittest.TestCase):
    """配置解析模块的单元测试"""
    
    def test_parse_line_empty(self):
        """测试空行解析"""
        self.assertEqual(parse_line(''), {})
        self.assertEqual(parse_line('  '), {})
        self.assertEqual(parse_line('# 注释'), {})
    
    def test_parse_line_global_directives(self):
        """测试全局指令解析"""
        self.assertEqual(
            parse_line('logfile /var/log/rinetd.log'),
            {'type': 'logfile', 'path': '/var/log/rinetd.log'}
        )
        self.assertEqual(
            parse_line('logcommon'),
            {'type': 'logcommon'}
        )
        self.assertEqual(
            parse_line('allow 192.168.1.*'),
            {'type': 'allow', 'pattern': '192.168.1.*'}
        )
        self.assertEqual(
            parse_line('deny 10.0.0.*'),
            {'type': 'deny', 'pattern': '10.0.0.*'}
        )
    
    def test_parse_line_forward_rule(self):
        """测试转发规则解析"""
        self.assertEqual(
            parse_line('0.0.0.0 8080 example.com 80'),
            {
                'type': 'rule',
                'bind_ip': '0.0.0.0',
                'bind_port': 8080,
                'target_ip': 'example.com',
                'target_port': 80
            }
        )
        
        # 带注释的行
        self.assertEqual(
            parse_line('127.0.0.1 2222 192.168.1.100 22 # SSH转发'),
            {
                'type': 'rule',
                'bind_ip': '127.0.0.1',
                'bind_port': 2222,
                'target_ip': '192.168.1.100',
                'target_port': 22
            }
        )
    
    def test_parse_line_invalid(self):
        """测试无效行解析"""
        # 端口号无效
        self.assertEqual(
            parse_line('0.0.0.0 invalid example.com 80')['type'],
            'error'
        )
        
        # 参数不足
        self.assertEqual(
            parse_line('0.0.0.0 8080 example.com')['type'],
            'error'
        )
    
    def test_load_config(self):
        """测试配置文件加载"""
        # 创建临时配置文件
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as f:
            f.write("# 测试配置\n")
            f.write("logfile /tmp/test.log\n")
            f.write("logcommon\n")
            f.write("allow 192.168.1.*\n")
            f.write("deny 10.0.0.*\n")
            f.write("0.0.0.0 8080 example.com 80\n")
            f.write("127.0.0.1 2222 192.168.1.100 22\n")
            f.write("# 无效行\n")
            f.write("invalid line\n")
        
        try:
            rules = load_config(f.name)
            
            # 验证规则数量
            self.assertEqual(len(rules), 2)
            
            # 验证第一条规则
            self.assertEqual(rules[0].bind_ip, '0.0.0.0')
            self.assertEqual(rules[0].bind_port, 8080)
            self.assertEqual(rules[0].target_ip, 'example.com')
            self.assertEqual(rules[0].target_port, 80)
            self.assertEqual(rules[0].allow_patterns, ['192.168.1.*'])
            self.assertEqual(rules[0].deny_patterns, ['10.0.0.*'])
            
            # 验证第二条规则
            self.assertEqual(rules[1].bind_ip, '127.0.0.1')
            self.assertEqual(rules[1].bind_port, 2222)
            self.assertEqual(rules[1].target_ip, '192.168.1.100')
            self.assertEqual(rules[1].target_port, 22)
            self.assertEqual(rules[1].allow_patterns, ['192.168.1.*'])
            self.assertEqual(rules[1].deny_patterns, ['10.0.0.*'])
        finally:
            # 清理临时文件
            os.unlink(f.name)


if __name__ == '__main__':
    unittest.main()