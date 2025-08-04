## **注: 本项目一个初版，由`chatgpt`生成开发文档，由`Trea`编辑器全程编写**  

--- 

# rinetd_py - Python实现的TCP/UDP端口转发工具
## 项目概述

rinetd_py 是使用 Python 重写的 rinetd（TCP 端口转发工具），实现与原版功能一致的端口转发、配置文件兼容与详细日志记录。

## 功能特性

- 支持 TCP/UDP 端口转发（监听本地任意 IP:端口，将流量转发到指定目标 IP:端口）
- 支持 IPv4 / IPv6
- 支持配置文件（兼容并扩展 rinetd 配置格式）
- 支持访问控制（allow/deny IP 地址匹配规则）
- 支持详细日志记录（连接建立、断开、失败、流量统计等）
- 支持热重载配置（Linux 使用 SIGHUP，Windows 使用文件变更检测）
- 运行状态监控（活动连接数、流量统计）
- 支持标准日志格式（logcommon）
- 异常捕获与容错处理
- UDP 转发支持（适用于 DNS、游戏服务器等场景）
- 源地址绑定支持（通过 src 选项指定出站连接的源 IP）
- UDP 连接超时控制（通过 timeout 选项自定义超时时间）

## 系统要求

- Python 3.9 或更高版本
- 支持 Windows、Linux、macOS 等主流操作系统
- 监听低端口（<1024）需要管理员/root权限

## 安装方法

```bash
# 克隆仓库
git clone https://github.com/yourusername/rinetd_py.git
cd rinetd_py

# 安装依赖（如果有）
pip install -r requirements.txt
```

## 使用方法

### 基本用法

```bash
# 使用默认配置文件 rinetd.conf
python main.py

# 指定配置文件
python main.py --config /path/to/rinetd.conf

# 前台运行模式
python main.py --foreground

# 指定日志文件
python main.py --log /path/to/rinetd.log

# 组合使用多个选项
python main.py --config /path/to/rinetd.conf --foreground --log /path/to/rinetd.log
```

### 完整运行示例

#### 示例1：HTTP代理转发

1. 创建配置文件 `http_proxy.conf`：

```
# 将本地8080端口的HTTP请求转发到远程Web服务器
0.0.0.0 8080 example.com 80
```

2. 启动服务：

```bash
python main.py --config http_proxy.conf --foreground
```

3. 测试转发：

```bash
curl http://localhost:8080
# 或使用浏览器访问 http://localhost:8080
```

#### 示例2：DNS转发（UDP）

1. 创建配置文件 `dns_forward.conf`：

```
# 将本地DNS请求转发到Google DNS
0.0.0.0 53 8.8.8.8 53 udp timeout=30
```

2. 以管理员/root权限启动服务：

```bash
sudo python main.py --config dns_forward.conf
```

3. 测试DNS转发：

```bash
nslookup example.com 127.0.0.1
```

#### 示例3：多端口转发

1. 创建配置文件 `multi_forward.conf`：

```
# 日志设置
logfile /var/log/rinetd.log
logcommon

# 访问控制
allow 192.168.0.*
deny 10.0.0.*

# HTTP转发
0.0.0.0 8080 example.com 80

# SSH转发
0.0.0.0 2222 internal-server.local 22 tcp src=192.168.1.5

# 游戏服务器转发
0.0.0.0 27015 game-server.example.com 27015 udp timeout=300
```

2. 启动服务：

```bash
python main.py --config multi_forward.conf
```

### 配置文件格式

配置文件格式与原版 rinetd 兼容，支持以下配置项：

#### 全局设置

```
# 日志文件路径
logfile /var/log/rinetd.log

# 使用通用日志格式（类似Apache）
logcommon
```

#### 访问控制规则

```
# 全局允许规则（支持通配符 * 和 ?）
allow 192.168.0.*
allow 10.0.?.5

# 全局拒绝规则
deny 10.0.0.*
```

#### 转发规则

基本格式：`绑定地址 绑定端口 目标地址 目标端口 [协议] [选项]`

- **绑定地址**：本地监听的IP地址，可以是IPv4或IPv6地址，使用`0.0.0.0`表示所有IPv4地址，`::`表示所有IPv6地址
- **绑定端口**：本地监听的端口号
- **目标地址**：转发目标的IP地址或域名
- **目标端口**：转发目标的端口号
- **协议**（可选）：`tcp`（默认）或`udp`
- **选项**（可选）：
  - `src=<源地址>`：指定出站连接的源IP地址
  - `timeout=<秒数>`：UDP连接的超时时间（默认60秒）

```
# TCP转发示例
0.0.0.0 8080 example.com 80                    # TCP转发（默认）
127.0.0.1 2222 192.168.1.100 22 tcp           # 显式指定TCP
0.0.0.0 8081 api.example.com 8081 tcp src=192.168.1.5  # 带源地址绑定的TCP转发

# UDP转发示例
0.0.0.0 53 8.8.8.8 53 udp                    # UDP转发（DNS）
0.0.0.0 53 8.8.8.8 53 udp timeout=120        # 带超时设置的UDP转发
0.0.0.0 27015 game.example.com 27015 udp src=192.168.1.10  # 带源地址绑定的UDP转发

# IPv6示例
::1 8443 2001:db8::1 443 tcp                 # IPv6 TCP转发
:: 53 2001:4860:4860::8888 53 udp            # IPv6 UDP转发
```

#### 规则特定的访问控制

在转发规则前添加的访问控制规则仅适用于该规则：

```
# 只允许特定IP访问此规则
allow 10.0.0.5
0.0.0.0 3389 192.168.1.200 3389
```

详细配置示例请参考 `rinetd.conf.example` 文件。

### 热重载配置

配置文件可以在运行时重新加载，无需重启服务：

- **Linux 系统**：发送 SIGHUP 信号
  ```bash
  # 使用进程ID
  kill -HUP $(pidof python main.py)
  
  # 或者如果使用systemd
  systemctl kill -s HUP rinetd_py
  ```

- **Windows 系统**：修改配置文件后自动检测并重载

### 操作手册

#### 状态监控

运行时可以通过日志文件查看连接状态和流量统计：

```bash
# 查看实时日志
tail -f /var/log/rinetd.log
```

#### 常见问题排查

1. **无法绑定端口**
   - 检查端口是否已被其他程序占用：`netstat -tuln | grep <端口号>`
   - 低端口号（<1024）需要管理员/root权限
   - 检查防火墙设置

2. **连接被拒绝**
   - 检查访问控制规则（allow/deny）
   - 查看日志文件中的拒绝记录

3. **无法解析域名**
   - 确保目标地址使用IP而非域名，或确保系统DNS配置正确

4. **UDP转发不工作**
   - 确保协议正确指定为`udp`
   - 调整超时设置（timeout选项）
   - 检查防火墙是否允许UDP流量

#### 高级用法

1. **负载均衡**

   可以创建多条规则，将同一个本地端口转发到不同的目标服务器：

   ```
   # 轮询方式的简单负载均衡
   0.0.0.0 80 server1.example.com 80
   0.0.0.0 80 server2.example.com 80
   ```

2. **端口映射链**

   可以创建端口转发链，实现多级转发：

   ```
   # 第一级转发
   0.0.0.0 8080 localhost 8081
   
   # 第二级转发
   0.0.0.0 8081 final-server.example.com 80
   ```

3. **安全隧道**

   结合SSH隧道使用，创建加密通道：

   ```bash
   # 先创建SSH隧道
   ssh -L 8022:localhost:8022 user@remote-server
   
   # rinetd配置
   127.0.0.1 8022 internal-server 22
   ```

## 项目结构

```
rinetd_py/
├── main.py                # 程序入口
├── config.py              # 配置文件解析模块
├── forwarder.py           # 转发引擎模块
├── access_control.py      # 访问控制模块
├── logger.py              # 日志记录模块
├── monitor.py             # 状态监控模块
├── utils.py               # 辅助函数库
├── tests/                 # 单元测试
│   ├── test_config.py
│   └── ...
└── rinetd.conf.example    # 示例配置文件
```


