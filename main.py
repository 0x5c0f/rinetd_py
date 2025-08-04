import asyncio
import argparse
import os
import signal
import sys
from config import load_config, watch_config_changes
from forwarder import Forwarder
from logger import setup_logger

# 全局变量，用于热重载
forwarder = None
config_path = None


def reload_config_handler(signum, frame):
    """处理配置重载信号"""
    global forwarder, config_path
    if forwarder and config_path:
        print(f"重新加载配置文件: {config_path}")
        try:
            rules = load_config(config_path)
            forwarder.update_rules(rules)
            print(f"配置重载完成，当前规则数: {len(rules)}")
        except Exception as e:
            print(f"配置重载失败: {e}")


async def main():
    global forwarder, config_path
    
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='Python 实现的 rinetd 端口转发工具')
    parser.add_argument('--config', '-c', default='rinetd.conf', help='配置文件路径')
    parser.add_argument('--foreground', '-f', action='store_true', help='前台运行模式')
    parser.add_argument('--log', '-l', default=None, help='日志文件路径')
    args = parser.parse_args()
    
    config_path = args.config
    
    # 设置日志
    logger = setup_logger(args.log)
    logger.info(f"启动 rinetd_py，配置文件: {config_path}")
    
    # 加载配置
    try:
        rules = load_config(config_path)
        logger.info(f"加载了 {len(rules)} 条转发规则")
    except Exception as e:
        logger.error(f"配置加载失败: {e}")
        return
    
    # 创建转发器
    forwarder = Forwarder(rules, logger)
    
    # 设置信号处理（仅在类Unix系统）
    if os.name == 'posix':
        signal.signal(signal.SIGHUP, reload_config_handler)
        logger.info("已设置 SIGHUP 信号处理器用于配置热重载")
    else:
        # Windows 平台使用文件监控
        watch_task = asyncio.create_task(watch_config_changes(config_path, reload_config_handler))
        logger.info("已启动配置文件监控用于热重载")
    
    # 运行转发器
    try:
        await forwarder.run()
    except KeyboardInterrupt:
        logger.info("收到中断信号，正在关闭...")
    except Exception as e:
        logger.error(f"运行时错误: {e}")
    finally:
        await forwarder.stop()
        logger.info("服务已停止")


if __name__ == '__main__':
    asyncio.run(main())