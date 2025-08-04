from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
import os
import asyncio
import time
from fnmatch import fnmatch


@dataclass
class ForwardRule:
    bind_ip: str
    bind_port: int
    target_ip: str
    target_port: int
    protocol: str = "tcp"  # 默认为tcp，可选值：tcp, udp
    allow_patterns: List[str] = field(default_factory=list)
    deny_patterns: List[str] = field(default_factory=list)
    source_addr: Optional[str] = None  # 源地址绑定选项
    timeout: int = 72  # UDP超时时间（秒），默认72秒


@dataclass
class RinetdConfig:
    rules: List[ForwardRule] = field(default_factory=list)
    logfile: Optional[str] = None
    logcommon: bool = False
    global_allow: List[str] = field(default_factory=list)
    global_deny: List[str] = field(default_factory=list)


def parse_line(line: str) -> Dict[str, Any]:
    """解析配置文件中的单行"""
    # 移除注释
    if '#' in line:
        line = line[:line.index('#')]
    
    line = line.strip()
    if not line:
        return {}
    
    parts = line.split()
    
    # 处理全局指令
    if parts[0] == 'logfile' and len(parts) >= 2:
        return {'type': 'logfile', 'path': parts[1]}
    
    if parts[0] == 'logcommon':
        return {'type': 'logcommon'}
    
    if parts[0] == 'allow' and len(parts) >= 2:
        return {'type': 'allow', 'pattern': parts[1]}
    
    if parts[0] == 'deny' and len(parts) >= 2:
        return {'type': 'deny', 'pattern': parts[1]}
    
    # 处理转发规则
    if len(parts) >= 4:
        try:
            # 解析端口和协议
            bind_port_str = parts[1]
            target_port_str = parts[3]
            
            # 检查端口是否包含协议说明 (如 "80/tcp" 或 "53/udp")
            bind_protocol = 'tcp'
            if '/' in bind_port_str:
                bind_port_parts = bind_port_str.split('/')
                bind_port_str = bind_port_parts[0]
                if len(bind_port_parts) > 1 and bind_port_parts[1].lower() in ['tcp', 'udp']:
                    bind_protocol = bind_port_parts[1].lower()
            
            target_protocol = bind_protocol
            if '/' in target_port_str:
                target_port_parts = target_port_str.split('/')
                target_port_str = target_port_parts[0]
                if len(target_port_parts) > 1 and target_port_parts[1].lower() in ['tcp', 'udp']:
                    target_protocol = target_port_parts[1].lower()
            
            # 使用源端口协议作为规则协议
            protocol = bind_protocol
            
            result = {
                'type': 'rule',
                'bind_ip': parts[0],
                'bind_port': int(bind_port_str),
                'target_ip': parts[2],
                'target_port': int(target_port_str),
                'protocol': protocol,
                'source_addr': None,
                'timeout': 72  # 默认UDP超时时间为72秒
            }
            
            # 检查是否有协议指定（第5个参数）
            if len(parts) >= 5 and parts[4].lower() in ['tcp', 'udp']:
                result['protocol'] = parts[4].lower()
            
            # 解析选项 [src=x.x.x.x,timeout=1200]
            for i in range(4, len(parts)):
                part = parts[i]
                
                # 检查是否是选项格式 [option=value]
                if part.startswith('[') and (']' in part or i == len(parts) - 1):
                    # 提取选项字符串，移除 [ 和 ]
                    options_str = part.strip('[]')
                    if i < len(parts) - 1 and ']' not in part:
                        # 选项跨越多个部分
                        for j in range(i + 1, len(parts)):
                            next_part = parts[j]
                            options_str += ' ' + next_part.strip('[]')
                            if ']' in next_part:
                                break
                    
                    # 解析选项
                    options = options_str.split(',')
                    for option in options:
                        option = option.strip()
                        if '=' in option:
                            key, value = option.split('=', 1)
                            key = key.strip().lower()
                            value = value.strip()
                            
                            if key == 'src':
                                result['source_addr'] = value
                            elif key == 'timeout' and result['protocol'] == 'udp':
                                try:
                                    result['timeout'] = int(value)
                                except ValueError:
                                    pass  # 忽略无效的超时值
                
            return result
        except ValueError:
            # 端口解析错误
            return {'type': 'error', 'message': f"无效的端口号: {line}"}
    
    return {'type': 'error', 'message': f"无法解析的行: {line}"}


def load_config(path: str) -> List[ForwardRule]:
    """加载并解析配置文件，返回转发规则列表"""
    if not os.path.exists(path):
        raise FileNotFoundError(f"配置文件不存在: {path}")
    
    config = RinetdConfig()
    
    with open(path, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            result = parse_line(line)
            
            if not result:
                continue
            
            if result.get('type') == 'error':
                print(f"警告: 第 {line_num} 行 - {result['message']}")
                continue
            
            if result.get('type') == 'logfile':
                config.logfile = result['path']
            elif result.get('type') == 'logcommon':
                config.logcommon = True
            elif result.get('type') == 'allow':
                config.global_allow.append(result['pattern'])
            elif result.get('type') == 'deny':
                config.global_deny.append(result['pattern'])
            elif result.get('type') == 'rule':
                rule = ForwardRule(
                    bind_ip=result['bind_ip'],
                    bind_port=result['bind_port'],
                    target_ip=result['target_ip'],
                    protocol=result['protocol'],
                    target_port=result['target_port'],
                    source_addr=result['source_addr'],
                    timeout=result['timeout'],
                    allow_patterns=config.global_allow.copy(),
                    deny_patterns=config.global_deny.copy()
                )
                config.rules.append(rule)
    
    return config.rules


async def watch_config_changes(config_path: str, callback):
    """监控配置文件变更（Windows平台使用）"""
    if not os.path.exists(config_path):
        print(f"警告: 配置文件不存在，无法监控: {config_path}")
        return
    
    last_mtime = os.path.getmtime(config_path)
    
    while True:
        await asyncio.sleep(5)  # 每5秒检查一次
        
        try:
            current_mtime = os.path.getmtime(config_path)
            if current_mtime > last_mtime:
                print(f"检测到配置文件变更: {config_path}")
                last_mtime = current_mtime
                # 调用回调函数（模拟信号处理）
                callback(None, None)
        except Exception as e:
            print(f"监控配置文件时出错: {e}")


def is_ip_allowed(ip: str, rule: ForwardRule) -> bool:
    """检查IP是否被允许访问"""
    # 首先检查deny规则
    for pattern in rule.deny_patterns:
        if fnmatch(ip, pattern):
            return False
    
    # 如果没有allow规则，默认允许
    if not rule.allow_patterns:
        return True
    
    # 检查allow规则
    for pattern in rule.allow_patterns:
        if fnmatch(ip, pattern):
            return True
    
    # 默认拒绝
    return False