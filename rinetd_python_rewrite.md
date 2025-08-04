# rinetd Python 重写技术开发文档

## 1. 项目概述

本项目旨在使用 Python 重写 rinetd（TCP 端口转发工具），实现与原版功能一致的端口转发、配置文件兼容与详细日志记录，并在架构上进行优化以提升可维护性、可扩展性与生产环境部署能力。

---

## 2. 功能需求

### 2.1 核心功能

- 支持 TCP 端口转发（监听本地任意 IP:端口，将流量转发到指定目标 IP:端口）
- 支持 IPv4 / IPv6
- 支持配置文件（兼容 rinetd 配置格式）
- 支持访问控制（allow/deny IP 地址匹配规则）
- 支持详细日志记录（连接建立、断开、失败、流量统计等）
- 支持热重载配置（Linux 使用 SIGHUP，Windows 使用文件变更检测或手动重载）

### 2.2 附加功能

- 运行状态监控（活动连接数、流量统计）
- 支持标准日志格式（logcommon）
- 异常捕获与容错处理
- 可选支持 UDP 转发（阶段性目标）

---

## 3. 技术选型

| 组件   | 技术选型                                        | 说明                  |
| ---- | ------------------------------------------- | ------------------- |
| 编程语言 | Python 3.9+                                 | 支持 asyncio 完善，跨平台   |
| 并发模型 | asyncio 协程模型                                | 高效 I/O 并发，适合高连接数    |
| 日志系统 | Python logging 模块                           | 支持文件写入与日志格式化        |
| 配置解析 | 自定义文本解析 + dataclass                         | 兼容 rinetd 配置格式，类型安全 |
| 热重载  | Linux 使用 SIGHUP，Windows 监听配置文件修改时间          | 简单有效                |
| 部署方式 | systemd 服务 (Linux) / Windows Service / 守护进程 | 生产部署标准              |
| 单元测试 | pytest                                      | 高效自动化测试             |

---

## 4. 系统架构设计

### 4.1 模块划分

1. **配置管理模块**

   - 读取 rinetd 配置文件
   - 支持 allow/deny 规则解析
   - 支持动态重载（文件变更监控 or 信号触发）

2. **转发引擎模块**

   - 异步监听本地端口（asyncio.start\_server）
   - 异步建立目标连接（asyncio.open\_connection）
   - 双向流量转发（stream reader/writer relay）
   - 支持连接超时、异常断开处理

3. **访问控制模块**

   - 根据客户端 IP 地址匹配 allow/deny 规则
   - 支持 `?`、`*` 通配符匹配逻辑

4. **日志记录模块**

   - 统一日志格式（plain text / logcommon 格式）
   - 支持连接会话唯一 ID
   - 记录连接生命周期内事件（连接、断开、失败、字节统计）

5. **状态监控模块（可选）**

   - 实时统计当前活动连接数
   - 流量累计统计
   - 提供 API 或控制台输出

### 4.2 数据流示意图

```
[客户端连接] ---> [本地监听socket] ---> [访问控制] ---> [目标服务器连接]
                                  |                       |
                              [日志模块]             [日志模块]
                                  |                       |
                           [状态监控模块]         [状态监控模块]
```

---

## 5. 核心实现细节

### 5.1 配置文件解析

```python
@dataclass
class ForwardRule:
    bind_ip: str
    bind_port: int
    target_ip: str
    target_port: int
    allow_patterns: List[str]
    deny_patterns: List[str]
```

- 每行格式：`<bind_address> <bind_port> <target_address> <target_port>`
- 可选全局指令：`logfile <path>`、`logcommon`、`allow`、`deny`
- 解析后存储为 ForwardRule 对象列表

### 5.2 异步监听与转发

```python
async def handle_client(reader, writer, rule: ForwardRule):
    # 检查访问控制
    # 建立到目标服务器连接
    # 双向流量转发
    # 日志记录
```

- 使用 `asyncio.start_server` 启动监听
- 使用 `asyncio.open_connection` 连接目标服务器
- 使用 `asyncio.gather` 启动数据双向 relay 协程

### 5.3 访问控制匹配算法

- 使用 `fnmatch` 进行通配符匹配
- 匹配顺序：deny 优先 -> allow -> 默认拒绝

### 5.4 日志记录

- 每个连接 session\_id 通过 UUID4 生成
- 日志事件：连接建立、断开、失败、字节统计
- 日志格式：tab 分隔或 logcommon 格式

### 5.5 热重载实现

```python
signal.signal(signal.SIGHUP, reload_config_handler)
```

- Windows 使用文件修改时间监控（可选 watchdog 实现）

---

## 6. 性能优化方案

- asyncio 单线程高并发模型
- 可选 per-rule 多进程模式（multiprocessing）
- StreamReader/Writer 缓冲区优化
- 支持配置缓冲区大小与连接超时

---

## 7. 跨平台兼容性

- 监听低端口需管理员/root 权限
- 热重载在 Linux 使用 SIGHUP，在 Windows 使用文件监控
- Windows 无 fork，避免使用依赖 fork 的并发策略
- 使用标准 socket 接口实现 IPv4/IPv6

---

## 8. 项目目录结构

```
rinetd_py/
├── main.py                # 程序入口
├── config.py              # 配置文件解析模块
├── forwarder.py           # 转发引擎模块
├── access_control.py      # 访问控制模块
├── logger.py              # 日志记录模块
├── monitor.py             # 状态监控模块（可选）
├── utils.py               # 辅助函数库
├── tests/                 # 单元测试
│   ├── test_config.py
│   ├── test_forwarder.py
│   └── ...
└── rinetd.conf.example    # 示例配置文件
```

### main.py 基础代码框架

```python
import asyncio
from config import load_config
from forwarder import Forwarder
from logger import setup_logger

async def main():
    rules = load_config('rinetd.conf')
    forwarder = Forwarder(rules)
    await forwarder.run()

if __name__ == '__main__':
    asyncio.run(main())
```

### config.py 基础代码框架

```python
from dataclasses import dataclass
from typing import List

@dataclass
class ForwardRule:
    bind_ip: str
    bind_port: int
    target_ip: str
    target_port: int
    allow_patterns: List[str]
    deny_patterns: List[str]

def load_config(path: str) -> List[ForwardRule]:
    # 解析配置文件并返回 ForwardRule 列表
    pass
```

### forwarder.py 基础代码框架

```python
import asyncio
from access_control import AccessControl
from logger import Logger

class Forwarder:
    def __init__(self, rules):
        self.rules = rules
        self.logger = Logger()

    async def run(self):
        servers = []
        for rule in self.rules:
            server = await asyncio.start_server(
                lambda r, w: self.handle_client(r, w, rule),
                rule.bind_ip, rule.bind_port)
            servers.append(server)
        await asyncio.gather(*(s.serve_forever() for s in servers))

    async def handle_client(self, reader, writer, rule):
        # 访问控制
        # 建立目标连接
        # 双向流量转发
        pass
```

---

## 9. 生产部署方案

- Linux 使用 systemd 部署为守护进程
  - 配置 Restart=on-failure
  - 配置 StandardOutput 日志重定向
- Windows 使用 NSSM 注册为服务
- 提供命令行参数：
  - `--config <path>` 指定配置文件
  - `--foreground` 以前台模式运行（调试用）
- 日志文件滚动策略（logrotate 或内建轮转机制）

---

## 10. 单元测试与验证

- 使用 pytest 编写测试用例
- 测试点：
  - 配置文件解析正确性
  - 访问控制匹配逻辑
  - 转发连接建立与断开
  - 日志输出格式
  - 异常处理与资源释放

---

## 11. 未来扩展

- 支持 UDP 转发
- 支持流量限速、连接限流
- 提供 Prometheus 导出监控接口
- Web 管理界面与动态配置

---

## 12. 开发计划（示例）

| 阶段  | 时间    | 任务            |
| --- | ----- | ------------- |
| 阶段1 | 第1周   | 完成配置管理模块、日志模块 |
| 阶段2 | 第2-3周 | 完成转发引擎模块与访问控制 |
| 阶段3 | 第4周   | 日志完善与热重载功能    |
| 阶段4 | 第5周   | 性能测试与优化       |
| 阶段5 | 第6周   | 单元测试与文档撰写     |

---

## 13. 结论

Python 重写 rinetd 是技术上完全可行的。结合 asyncio 并发模型与标准库即可实现高并发低延迟的 TCP 转发器。项目开发周期短、可维护性高，易于后续扩展功能。只需在大规模连接与性能优化方面适当权衡，即可满足生产环境部署需求。

---

> 文档版本：v1.1 编写日期：2025-08-04

