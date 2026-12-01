+++
category = "extrusion"
aliases = ["欠挤出", "缺料", "断料纹", "under extrusion"]
materials = ["any"]
printers = ["any"]
evidence = "reference"
updated_at = "2026-12-01"
sources = ["prusa-under-extrusion", "prusa-max-volumetric-speed", "orca-flow-ratio", "ellis-extrusion-multiplier"]
+++

# 欠挤出与间歇缺料

先排除供料阻碍和配置错误，再区分流量系数偏差与高速时的熔融能力限制；两者不是同一个参数。

## 如何识别

- 壁面或填充线之间出现空隙
- 某些速度区段断续出料或伴随挤出异响

## 先问什么

- 缺料发生在所有速度还是高速、大面积区域？
- 卷盘、送料路径、挤出齿轮或喷嘴最近有变化吗？
- 实际喷嘴口径、层高、线宽与切片配置是否一致？

## 先做哪些检查

- 保留错误日志和发生缺料的高度、路径
- 核对机器、喷嘴与耗材配置
- 不要只增加流量系数来掩盖堵塞或高速供料不足

## 可能原因

### 送料路径、喷嘴或挤出机构存在阻碍。

编号 `under-extrusion-feed` · 依据 `prusa-under-extrusion`

- 检查线材是否顺畅供给
- 按该机型维护流程检查喷嘴和挤出机构

### 所需体积流量超过当前热端和材料组合可稳定提供的范围。

编号 `under-extrusion-capacity` · 依据 `prusa-max-volumetric-speed`

- 查看切片中的体积流量和实际速度限制
- 在保留流量系数时对比更保守的打印节奏

### 材料流量系数与当前材料组合不匹配。

编号 `under-extrusion-ratio` · 依据 `orca-flow-ratio`、`ellis-extrusion-multiplier`

- 排除明显机械供料故障后再测流量系数
- 记录基线、修正方式与最终实际值

## 需要试打时

- 满足稳定供料前提后，可使用 flow-comparison 做同盘流量对照
- 高速能力测试与流量系数测试分开，避免两个原因同时改变
