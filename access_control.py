from fnmatch import fnmatch
from typing import List
from config import ForwardRule
import logging


class AccessControl:
    """访问控制模块，负责根据规则检查IP地址是否允许访问"""
    
    def __init__(self, logger=None):
        self.logger = logger or logging.getLogger(__name__)
    
    def is_allowed(self, client_ip: str, rule: ForwardRule) -> bool:
        """检查客户端IP是否被允许访问
        
        Args:
            client_ip: 客户端IP地址
            rule: 转发规则，包含allow/deny模式
            
        Returns:
            bool: 如果允许访问返回True，否则返回False
        """
        # 首先检查deny规则（拒绝优先）
        for pattern in rule.deny_patterns:
            if self._match_pattern(client_ip, pattern):
                self.logger.debug(f"IP {client_ip} 匹配拒绝规则 {pattern}")
                return False
        
        # 如果没有allow规则，默认允许
        if not rule.allow_patterns:
            return True
        
        # 检查allow规则
        for pattern in rule.allow_patterns:
            if self._match_pattern(client_ip, pattern):
                self.logger.debug(f"IP {client_ip} 匹配允许规则 {pattern}")
                return True
        
        # 有allow规则但都不匹配，默认拒绝
        self.logger.debug(f"IP {client_ip} 不匹配任何允许规则，默认拒绝")
        return False
    
    def _match_pattern(self, ip: str, pattern: str) -> bool:
        """使用通配符匹配IP地址
        
        支持 * 和 ? 通配符:
        * 匹配0个或多个字符
        ? 匹配任意单个字符
        
        Args:
            ip: 要匹配的IP地址
            pattern: 匹配模式
            
        Returns:
            bool: 如果匹配返回True，否则返回False
        """
        return fnmatch(ip, pattern)