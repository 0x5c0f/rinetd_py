import socket
import os
import sys
import platform
from typing import Tuple, Optional


def get_ip_version(ip: str) -> int:
    """判断IP地址版本
    
    Args:
        ip: IP地址字符串
        
    Returns:
        4表示IPv4，6表示IPv6，0表示无效IP
    """
    try:
        socket.inet_pton(socket.AF_INET, ip)
        return 4
    except socket.error:
        try:
            socket.inet_pton(socket.AF_INET6, ip)
            return 6
        except socket.error:
            return 0


def is_root() -> bool:
    """检查当前进程是否具有管理员/root权限"""
    if os.name == 'nt':  # Windows
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except:
            return False
    else:  # Unix/Linux
        return os.geteuid() == 0


def check_port_available(ip: str, port: int) -> Tuple[bool, Optional[str]]:
    """检查指定的IP和端口是否可用于监听
    
    Args:
        ip: 要检查的IP地址
        port: 要检查的端口号
        
    Returns:
        (可用性, 错误信息): 如果可用返回(True, None)，否则返回(False, 错误信息)
    """
    # 确定地址族
    ip_version = get_ip_version(ip)
    if ip_version == 0:
        return False, f"无效的IP地址: {ip}"
    
    addr_family = socket.AF_INET if ip_version == 4 else socket.AF_INET6
    
    # 创建测试套接字
    sock = None
    try:
        sock = socket.socket(addr_family, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((ip, port))
        return True, None
    except socket.error as e:
        # 检查是否是权限问题
        if port < 1024 and not is_root():
            return False, f"监听端口 {port} 需要管理员/root权限"
        return False, f"无法绑定到 {ip}:{port}: {e}"
    finally:
        if sock:
            sock.close()


def get_system_info() -> dict:
    """获取系统信息"""
    return {
        'platform': platform.platform(),
        'python_version': platform.python_version(),
        'hostname': platform.node(),
        'processor': platform.processor(),
        'is_admin': is_root()
    }


def format_address(ip: str, port: int) -> str:
    """格式化地址为可读形式
    
    IPv6地址会被方括号包围
    """
    if get_ip_version(ip) == 6:
        return f"[{ip}]:{port}"
    return f"{ip}:{port}"