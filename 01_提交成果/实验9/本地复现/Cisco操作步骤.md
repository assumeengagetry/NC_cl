# 实验 9：OSPF 路由协议分析（Packet Tracer 9.0.1）

指导书只要求提交 PDF。以下材料供本地复查。

- [启用前工程](PacketTracer/OSPF9-Base.pkt) 已完成接线和地址配置，用于复测任务一。
- [区域 0 工程](PacketTracer/OSPF9-Area0.pkt) 已写入 OSPF 配置。重新打开后先等待链路和邻接收敛，也可点击 Fast Forward Time。
- [原始截图与输出](原始截图与输出.zip) 保留未裁剪窗口、命令回显和裁剪坐标。主机图将同一窗口的标题与内容区上下排列，省去中间的无关区域。

## 1. 拓扑与地址

| 设备 | 接口 | 地址 |
|---|---|---|
| R0 | Fa0/0 | 192.168.1.1/24 |
| R0 | Fa0/1 | 192.168.2.1/24 |
| R1 | Fa0/0 | 192.168.2.2/24 |
| R1 | Fa0/1 | 192.168.3.1/24 |
| R2 | Fa0/0 | 192.168.3.2/24 |
| R2 | Fa0/1 | 192.168.4.1/24 |
| PC0 | Fa0 | 192.168.1.2/24，网关 192.168.1.1 |
| PC1 | Fa0 | 192.168.1.3/24，网关 192.168.1.1 |
| PC2 | Fa0 | 192.168.4.2/24，网关 192.168.4.1 |
| PC3 | Fa0 | 192.168.4.3/24，网关 192.168.4.1 |

R0-Fa0/1 与 R1-Fa0/0、R1-Fa0/1 与 R2-Fa0/0 使用交叉线。两端 LAN 通过 2950-24 交换机接入。

## 2. 路由器批量配置

在每台 1841 的 CLI 中按块粘贴。第一次进入时对初始配置对话回答 `no`。

### R0

```text
enable
configure terminal
hostname R0
interface FastEthernet0/0
ip address 192.168.1.1 255.255.255.0
no shutdown
exit
interface FastEthernet0/1
ip address 192.168.2.1 255.255.255.0
no shutdown
end
```

### R1

```text
enable
configure terminal
hostname R1
interface FastEthernet0/0
ip address 192.168.2.2 255.255.255.0
no shutdown
exit
interface FastEthernet0/1
ip address 192.168.3.1 255.255.255.0
no shutdown
end
```

### R2

```text
enable
configure terminal
hostname R2
interface FastEthernet0/0
ip address 192.168.3.2 255.255.255.0
no shutdown
exit
interface FastEthernet0/1
ip address 192.168.4.1 255.255.255.0
no shutdown
end
```

PC 地址在 Desktop → IP Configuration → Static 填写。启用 OSPF 前先在 R0 查看基线路由并保存下列输出。

```text
R0#show ip interface brief
R0#show ip route
R0#ping 192.168.2.2
```

在 R1 执行 `ping 192.168.3.2`。两个相邻接口测试若初次只有 4/5，查看 `show ip interface brief`，确认两个接口都为 up/up，再重复原命令。本次两段复测均为 5/5。

在 PC0 的 Command Prompt 保存 `ping 192.168.1.3` 的成功结果，再保存 `ping 192.168.4.2` 的失败结果。

## 3. 启用单区域 OSPF

三台路由器的进程号均为 1，所有六个接口进入 area 0。命令使用通配符掩码。

```text
! R0
enable
configure terminal
router ospf 1
network 192.168.1.0 0.0.0.255 area 0
network 192.168.2.0 0.0.0.255 area 0
end

! R1
enable
configure terminal
router ospf 1
network 192.168.2.0 0.0.0.255 area 0
network 192.168.3.0 0.0.0.255 area 0
end

! R2
enable
configure terminal
router ospf 1
network 192.168.3.0 0.0.0.255 area 0
network 192.168.4.0 0.0.0.255 area 0
end
```

在三台路由器各执行 `write memory`。等待相邻接口达到 FULL，初次建立邻接可能需要多个 Hello 周期。执行下列命令，遇到分页用空格继续。

```text
show ip ospf
show ip ospf neighbor
show ip route
show ip route ospf
show ip interface brief
```

先在 R0 和 R2 分别确认对端局域网的 O 路由，再从 PC0 依次执行 `ping 192.168.4.2` 和 `ping 192.168.4.3`。本次两台远端主机首次各返回 3/4，保持配置复测均为 4/4。

## 4. Simulation 模式下复查 R1 发往 R0 的 Hello

1. 在区域 0 工程中确认 R1 左右邻居均为 FULL。进入 Simulation，在 Edit Filters 的 IPv4 中勾选 OSPF，核实 Visible Events 包含 OSPF。
2. 本机展开事件表时 Packet Tracer 曾退出。重开后保留包含 OSPF 的全部协议，点 Event List 收起列表，使用底部 Capture / Forward 单步推进。点拓扑信封，查看 OSI Model 中的设备名、方向、协议与端口。若遇到来自交换机的 STP，继续推进。
3. 本次仿真时钟 00:01:20.512 在 Router1 看到由 FastEthernet0/0 发出的 OSPF HELLO，下一步 00:01:20.513 在 Router0 收到，源设备为 Router1，接收口为 FastEthernet0/1。重开后时刻、选举角色与倒计时可能改变。
4. 在 Router0 选择 Inbound PDU Details。滚动查看完整字段，也可在该标签按 Tab，再按 Page Down。实测源地址 192.168.2.2，目的地址 224.0.0.5，Router ID 192.168.3.1，Area ID 0.0.0.0，Hello 10 秒，Dead 40 秒。

在 R1 和 R0 分别执行以下两条命令，核对接口参数与接收端邻居行。

```text
R1#show ip ospf interface FastEthernet0/0
R0#show ip ospf neighbor
```

R0 对应行的 Neighbor ID 是 192.168.3.1，Address 是 192.168.2.2，Interface 是本地 FastEthernet0/1。本次收到 Hello 后，该行显示 FULL/DR，Dead Time 为 00:00:40。
