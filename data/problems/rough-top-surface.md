+++
category = "surface"
aliases = ["顶面", "表面粗糙", "顶部缝隙", "top surface"]
materials = ["PLA", "PETG"]
printers = ["any"]
evidence = "reference"
updated_at = "2026-12-01"
sources = ["orca-flow-ratio", "ellis-extrusion-multiplier", "ellis-cooling", "prusa-max-volumetric-speed"]
+++

# 顶面粗糙、缝隙或鼓包

顶面观感需要同时看出料、下方支撑结构与冷却；表面更光滑不能直接证明尺寸或强度更好。

## 如何识别

- 顶层线条之间有缝隙
- 顶面堆料、凸起或局部下陷

## 先问什么

- 异常集中在边缘、细小区域还是宽阔中央？
- 顶层数量、填充、熨烫和顶面速度是什么？
- 同一材料在其他模型或单件打印中是否也出现？

## 先做哪些检查

- 先检查切片预览，记录熨烫是否开启
- 保留同光线、同方向的中央与边缘细节
- 把外观评分和尺寸、强度要求分别列出

## 可能原因

### 出料比例偏离当前材料需要。

编号 `top-flow` · 依据 `orca-flow-ratio`、`ellis-extrusion-multiplier`

- 观察缝隙与堆料是否随流量对照有一致变化
- 比较宽阔中央并保留边缘照片

### 试件结构或首层影响传递到顶面。

编号 `top-structure` · 依据 `ellis-extrusion-multiplier`

- 核对顶面下方的填充与实心层结构
- 比较时固定模型高度、层数与填充

### 小区域的打印节奏与冷却改变表面表现。

编号 `top-cooling` · 依据 `ellis-cooling`、`prusa-max-volumetric-speed`

- 查看最低层时间引发的降速
- 记录同盘数量和实际切片速度

## 需要试打时

- 使用 flow-comparison 优先做一个参数的同盘筛选
- 候选值再打印实际模型关键局部，确认原有缺陷确实改善
