# 实验 8 在 Cisco Packet Tracer 中的操作

**交作业时只上传报告 PDF。** 本目录用于自己复做或演示。下文从空白工程开始，已配好的三个阶段也可直接打开。

| 要演示的现象 | 双击打开 | 首先做什么 |
|---|---|---|
| 两台主机各用一个固定地址 | [NAT8-Static.pkt](PacketTracer/NAT8-Static.pkt) | 在 Router0 看转换表，再从两台 PC ping PC2 |
| 一个池地址被先发主机占用 | [NAT8-Dynamic.pkt](PacketTracer/NAT8-Dynamic.pkt) | 清空动态项，分别按 PC0 先发、PC1 先发做两轮 |
| 两台主机同时共享一个地址 | [NAT8-PAT.pkt](PacketTracer/NAT8-PAT.pkt) | 连续启动两个 Ping，立即看 Router0 的转换表 |

## 1. 放设备与接线

在左下角 **Network Devices → Routers** 放两台 **Router-PT**，在 **Switches** 放一台 **2960-24TT**，在 **End Devices** 放三台 **PC-PT**。设备命名使用 Router0、Router1、Switch0、PC0、PC1、PC2。

| 第一端 | 第二端 | 线型 |
|---|---|---|
| PC0 FastEthernet0 | Switch0 FastEthernet0/1 | Copper Straight-Through |
| PC1 FastEthernet0 | Switch0 FastEthernet0/2 | Copper Straight-Through |
| Switch0 FastEthernet0/3 | Router0 FastEthernet0/0 | Copper Straight-Through |
| Router0 Serial2/0 | Router1 Serial2/0 | Serial DCE，先点 Router0 |
| Router1 FastEthernet0/0 | PC2 FastEthernet0 | Copper Cross-Over |

本次 Router-PT 已有 Serial2/0。若使用的路由器没有串口，在 **Physical** 关机，安装兼容串口模块（Router-PT 可用 PT-ROUTER-NM-1S），再开机。接口号若有变化，后面的命令也要对应修改。

## 2. 给主机和路由器配地址

逐台点击 PC，打开 **Desktop → IP Configuration → Static**，填写以下三栏。

| 主机 | IPv4 Address | Subnet Mask | Default Gateway |
|---|---|---|---|
| PC0 | 192.168.1.2 | 255.255.255.0 | 192.168.1.1 |
| PC1 | 192.168.1.3 | 255.255.255.0 | 192.168.1.1 |
| PC2 | 211.211.211.2 | 255.255.255.0 | 211.211.211.1 |

点击路由器进入 **CLI**。初次开机若问是否进入初始配置对话，输入 `no`，回车，再按一次回车。下面每行是一条命令。

**Router0**

```text
enable
configure terminal
hostname Router0
interface FastEthernet0/0
ip address 192.168.1.1 255.255.255.0
no shutdown
exit
interface Serial2/0
ip address 200.1.1.1 255.255.255.0
clock rate 64000
no shutdown
exit
ip route 0.0.0.0 0.0.0.0 200.1.1.2
end
```

**Router1**

```text
enable
configure terminal
hostname Router1
interface FastEthernet0/0
ip address 211.211.211.1 255.255.255.0
no shutdown
exit
interface Serial2/0
ip address 200.1.1.2 255.255.255.0
no shutdown
end
```

两台路由器分别执行 `show ip interface brief` 和 `show ip route`。用到的两个接口应为 **up/up**。Router1 只保留直连网段。Router0 执行 `show controllers serial 2/0`，本次显示 **DCE V.35, clock rate 64000**。若长输出停在 `--More--`，按空格翻页或按 `q` 退出。

然后做五项测试。PC 命令在 **Desktop → Command Prompt** 输入，路由器命令在 CLI 输入。

| 位置 | 命令 | 本次结果 |
|---|---|---|
| PC0 | `ping 192.168.1.1` | 4/4 |
| PC1 | `ping 192.168.1.1` | 4/4 |
| PC2 | `ping 211.211.211.1` | 4/4 |
| Router0 | `ping 200.1.1.2` | 5/5 |
| Router0 | `ping 211.211.211.2` | 5/5 |

## 3. 静态 NAT

回到 Router0。以下各阶段的第一条命令均从 `Router0#` 输入。如果是 `Router0>`，先输入 `enable`。

```text
configure terminal
interface FastEthernet0/0
ip nat inside
exit
interface Serial2/0
ip nat outside
exit
ip nat inside source static 192.168.1.2 200.1.1.3
ip nat inside source static 192.168.1.3 200.1.1.4
end
show ip nat translations
```

先记录两条固定映射。随后 PC0 和 PC1 分别执行 `ping 211.211.211.2`，收齐回应后马上回 Router0 再执行 `show ip nat translations`。本次固定映射仍在，还能看到两台 PC 的 ICMP 临时项。

**查看同一对请求和应答**

1. 在主窗口右下角点 **Simulation**，点 **Edit Filters**，仅勾选 **IPv4 → ICMP**。关闭筛选窗口，确认可见协议显示 ICMP。
2. 在 PC0 的 Command Prompt 执行 `ping 211.211.211.2`。回主窗口点 **Capture / Forward**，直到事件列表中出现 Router0。
3. 点 **At Device = Router0、Last Device = Switch0** 的第一条请求。在同一事件内分别点 **Inbound PDU Details** 和 **Outbound PDU Details**。记录 IP 区的 SRC IP、DST IP，以及 ICMP 区的 Type、ID、Seq Number。
4. 继续推进，点 **At Device = Router0、Last Device = Router1** 的对应应答。记录同样两页，用 Echo 标识和序号与请求配对。本次序号为 17。请求源地址从 192.168.1.2 变成 200.1.1.3，应答目的地址反向还原。
5. 让本轮 Ping 结束，查看 PC0 已返回提示符，再回 **Realtime**。

## 4. 动态 NAT 的两轮对照

先在 Router0 清除临时项并查看转换表。永久静态行需要逐条移除。

```text
clear ip nat translation *
show ip nat translations
configure terminal
no ip nat inside source static 192.168.1.2 200.1.1.3
no ip nat inside source static 192.168.1.3 200.1.1.4
end
show ip nat translations
```

确认两条固定映射都已移除，再输入动态配置。

```text
configure terminal
access-list 1 permit 192.168.1.0 0.0.0.255
ip nat pool scu 200.1.1.3 200.1.1.3 netmask 255.255.255.0
ip nat inside source list 1 pool scu
end
show ip nat translations
show ip nat statistics
```

1. **第一轮**先看统计末行，确认 `total addresses 1, allocated 0`。PC0 执行 `ping 211.211.211.2`。在 Router0 看转换表与统计，确认 192.168.1.2 使用 200.1.1.3，池显示 `allocated 1 (100%)`。
2. 马上让 PC1 执行相同的 Ping。它仍在等回应时，回 Router0 再执行 `show ip nat translations` 和 `show ip nat statistics`。返回 PC1，等四次请求全部结束。保留这个失败结果。
3. **第二轮**待两台 PC 的命令结束，在 Router0 执行 `clear ip nat translation *`，再次查表和统计，确认 `allocated 0`。由 PC1 先发、PC0 后发，按相同顺序观察。本次成功者变为 PC1。
4. 如果第二台也通，先看第二台发起时第一条映射是否仍在，再看动态规则中有无 `overload`。恢复单地址、无 overload、第一台仍占用的条件，再做该轮对照。

## 5. PAT 与同时有效的表项

第一行从 Router0 的特权模式输入。做完三个查看或清理命令，确认转换表为空且已分配数为 0，再继续后半段配置。

```text
clear ip nat translation *
show ip nat translations
show ip nat statistics
configure terminal
no ip nat inside source list 1 pool scu
ip nat inside source list 1 pool scu overload
end
```

打开 PC0 和 PC1 的 Command Prompt，在两台分别输入 `ping 211.211.211.2`，前后紧接着发出。立即切到 Router0 执行以下两条，保留表头，最后返回两台 PC 分别记录完整统计。

```text
show ip nat translations
show ip nat statistics
```

本次复测，PC0、PC1 均为 4 发 4 收。同一张表中可找到 `192.168.1.2:5 → 200.1.1.3:5` 和 `192.168.1.3:5 → 200.1.1.3:1024`。两台主机使用相同的内部标识，Router0 为第二台分配不同的外部标识。复做时标识数值可变，以同一张表内的实际记录为准。如果只看到一台，保持配置，重新紧接着运行两台的 Ping，并在表项到期前取表。

## 报告与提交

报告按课程模板填写身份、日期、目的、环境和实验步骤。每项验证附软件截图，写明设备、测试先后、命令和观察结果。静态 NAT 用同一 ICMP 请求和应答的四个 PDU 视图回答第 3、4 题。动态 NAT 保留失败的 Ping 与满池统计。PAT 同时保留两台主机在一张表内的有效记录。报告正文已按图号回答全部八题。

向课程平台上传实验 8 成果目录中的 `06_实验8_许盛凯_2024141460445.pdf`。Overleaf ZIP 用于编辑，可上传到 Overleaf，选择 XeLaTeX 和主文件 `main.tex`。本目录的三个工程供复现。
