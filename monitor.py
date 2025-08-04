import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
import time
from logger import Logger


class Monitor:
    """状态监控模块，负责统计连接数和流量"""
    
    def __init__(self, logger: Optional[Logger] = None):
        self.logger = logger
        self.start_time = datetime.now()
        self.stats = {
            'total_connections': 0,
            'active_connections': 0,
            'rejected_connections': 0,
            'bytes_in': 0,
            'bytes_out': 0,
            'last_reset': self.start_time
        }
    
    def connection_opened(self):
        """记录新连接"""
        self.stats['total_connections'] += 1
        self.stats['active_connections'] += 1
    
    def connection_closed(self):
        """记录连接关闭"""
        self.stats['active_connections'] = max(0, self.stats['active_connections'] - 1)
    
    def connection_rejected(self):
        """记录被拒绝的连接"""
        self.stats['rejected_connections'] += 1
    
    def update_traffic(self, bytes_in: int = 0, bytes_out: int = 0):
        """更新流量统计"""
        self.stats['bytes_in'] += bytes_in
        self.stats['bytes_out'] += bytes_out
    
    def reset_stats(self):
        """重置统计数据"""
        self.stats['total_connections'] = 0
        self.stats['rejected_connections'] = 0
        self.stats['bytes_in'] = 0
        self.stats['bytes_out'] = 0
        self.stats['last_reset'] = datetime.now()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取当前统计数据"""
        uptime = (datetime.now() - self.start_time).total_seconds()
        stats_time = (datetime.now() - self.stats['last_reset']).total_seconds()
        
        result = self.stats.copy()
        result['uptime'] = uptime
        result['stats_time'] = stats_time
        
        # 计算平均值
        if stats_time > 0:
            result['connections_per_second'] = self.stats['total_connections'] / stats_time
            result['bytes_in_per_second'] = self.stats['bytes_in'] / stats_time
            result['bytes_out_per_second'] = self.stats['bytes_out'] / stats_time
        else:
            result['connections_per_second'] = 0
            result['bytes_in_per_second'] = 0
            result['bytes_out_per_second'] = 0
        
        return result
    
    def print_stats(self):
        """打印当前统计数据"""
        stats = self.get_stats()
        uptime_str = self._format_duration(stats['uptime'])
        stats_time_str = self._format_duration(stats['stats_time'])
        
        print(f"\n--- rinetd_py 状态报告 ---")
        print(f"运行时间: {uptime_str}")
        print(f"统计周期: {stats_time_str}")
        print(f"活动连接: {stats['active_connections']}")
        print(f"总连接数: {stats['total_connections']}")
        print(f"被拒连接: {stats['rejected_connections']}")
        print(f"入站流量: {self._format_bytes(stats['bytes_in'])} ({self._format_bytes(stats['bytes_in_per_second'])}/s)")
        print(f"出站流量: {self._format_bytes(stats['bytes_out'])} ({self._format_bytes(stats['bytes_out_per_second'])}/s)")
        print(f"连接频率: {stats['connections_per_second']:.2f} 连接/秒")
        print("-------------------------")
    
    def _format_duration(self, seconds: float) -> str:
        """格式化持续时间"""
        days, remainder = divmod(int(seconds), 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes, seconds = divmod(remainder, 60)
        
        if days > 0:
            return f"{days}天 {hours}小时 {minutes}分 {seconds}秒"
        elif hours > 0:
            return f"{hours}小时 {minutes}分 {seconds}秒"
        elif minutes > 0:
            return f"{minutes}分 {seconds}秒"
        else:
            return f"{seconds}秒"
    
    def _format_bytes(self, bytes_count: float) -> str:
        """格式化字节数"""
        if bytes_count < 1024:
            return f"{bytes_count:.2f} B"
        elif bytes_count < 1024 * 1024:
            return f"{bytes_count/1024:.2f} KB"
        elif bytes_count < 1024 * 1024 * 1024:
            return f"{bytes_count/(1024*1024):.2f} MB"
        else:
            return f"{bytes_count/(1024*1024*1024):.2f} GB"


async def monitor_task(monitor: Monitor, interval: int = 60):
    """定期打印监控统计信息"""
    while True:
        await asyncio.sleep(interval)
        monitor.print_stats()