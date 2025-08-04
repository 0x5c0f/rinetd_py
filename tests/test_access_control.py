import unittest
import os
import sys

# 添加父目录到路径，以便导入模块
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from access_control import AccessControl
from config import ForwardRule


class TestAccessControl(unittest.TestCase):
    """访问控制模块的单元测试"""
    
    def setUp(self):
        self.access_control = AccessControl()
    
    def test_match_pattern(self):
        """测试通配符匹配"""
        # 精确匹配
        self.assertTrue(self.access_control._match_pattern('192.168.1.1', '192.168.1.1'))
        self.assertFalse(self.access_control._match_pattern('192.168.1.1', '192.168.1.2'))
        
        # 通配符 * 匹配
        self.assertTrue(self.access_control._match_pattern('192.168.1.1', '192.168.*.*'))
        self.assertTrue(self.access_control._match_pattern('192.168.1.1', '192.168.1.*'))
        self.assertTrue(self.access_control._match_pattern('192.168.1.1', '*'))
        self.assertFalse(self.access_control._match_pattern('192.168.1.1', '192.169.*.*'))
        
        # 通配符 ? 匹配
        self.assertTrue(self.access_control._match_pattern('192.168.1.1', '192.168.1.?'))
        self.assertTrue(self.access_control._match_pattern('192.168.1.1', '192.168.?.1'))
        self.assertFalse(self.access_control._match_pattern('192.168.1.1', '192.168.?.?'))
        
        # IPv6 地址匹配
        self.assertTrue(self.access_control._match_pattern('2001:db8::1', '2001:db8::*'))
        self.assertTrue(self.access_control._match_pattern('2001:db8::1', '2001:*'))
    
    def test_is_allowed(self):
        """测试访问控制规则匹配"""
        # 创建测试规则
        rule_no_patterns = ForwardRule(
            bind_ip='0.0.0.0',
            bind_port=8080,
            target_ip='example.com',
            target_port=80
        )
        
        rule_with_allow = ForwardRule(
            bind_ip='0.0.0.0',
            bind_port=8080,
            target_ip='example.com',
            target_port=80,
            allow_patterns=['192.168.1.*', '10.0.0.1']
        )
        
        rule_with_deny = ForwardRule(
            bind_ip='0.0.0.0',
            bind_port=8080,
            target_ip='example.com',
            target_port=80,
            deny_patterns=['192.168.1.*', '10.0.0.1']
        )
        
        rule_with_both = ForwardRule(
            bind_ip='0.0.0.0',
            bind_port=8080,
            target_ip='example.com',
            target_port=80,
            allow_patterns=['192.168.*.*', '10.*.*.*'],
            deny_patterns=['192.168.1.*', '10.0.0.1']
        )
        
        # 测试无规则情况（默认允许）
        self.assertTrue(self.access_control.is_allowed('192.168.1.1', rule_no_patterns))
        self.assertTrue(self.access_control.is_allowed('10.0.0.1', rule_no_patterns))
        
        # 测试只有allow规则（匹配允许，不匹配拒绝）
        self.assertTrue(self.access_control.is_allowed('192.168.1.1', rule_with_allow))
        self.assertTrue(self.access_control.is_allowed('10.0.0.1', rule_with_allow))
        self.assertFalse(self.access_control.is_allowed('172.16.0.1', rule_with_allow))
        
        # 测试只有deny规则（匹配拒绝，不匹配允许）
        self.assertFalse(self.access_control.is_allowed('192.168.1.1', rule_with_deny))
        self.assertFalse(self.access_control.is_allowed('10.0.0.1', rule_with_deny))
        self.assertTrue(self.access_control.is_allowed('172.16.0.1', rule_with_deny))
        
        # 测试同时有allow和deny规则（deny优先）
        self.assertFalse(self.access_control.is_allowed('192.168.1.1', rule_with_both))  # 匹配deny
        self.assertFalse(self.access_control.is_allowed('10.0.0.1', rule_with_both))    # 匹配deny
        self.assertTrue(self.access_control.is_allowed('192.168.2.1', rule_with_both))  # 匹配allow
        self.assertTrue(self.access_control.is_allowed('10.1.0.1', rule_with_both))     # 匹配allow
        self.assertFalse(self.access_control.is_allowed('172.16.0.1', rule_with_both))  # 不匹配allow


if __name__ == '__main__':
    unittest.main()