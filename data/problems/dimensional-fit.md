+++
category = "geometry"
aliases = ["尺寸", "公差", "孔太小", "装配", "tolerance"]
materials = ["PLA", "PETG"]
printers = ["any"]
evidence = "reference"
updated_at = "2026-12-01"
sources = ["ellis-extrusion-multiplier", "orca-calibration-guide"]
+++

# 孔轴配合与尺寸偏差

先确定装配目标和测量位置，再区分设计间隙、材料与打印过程偏差；不以一件模型的外形误差直接修改运动轴步距。

## 如何识别

- 孔与轴装不进去或配合过松
- 标称尺寸与冷却后测量值存在偏差

## 先问什么

- 需要滑动、定位、压入还是单纯符合标称尺寸？
- 测量了哪些方向、位置，使用什么工具？
- 只有首层或局部偏差，还是多个尺寸呈一致趋势？

## 先做哪些检查

- 记录单位、名义尺寸、测量工具和原始读数
- 先确认模型没有意外缩放
- 外观改良不能替代尺寸测量或实际装配

## 可能原因

### 设计间隙与目标装配方式不匹配。

编号 `fit-design` · 依据 `orca-calibration-guide`

- 先写清目标配合状态
- 保持原始比例比较少量几何间隙

### 出料、首层或局部表面凸起干扰测量与配合。

编号 `fit-process` · 依据 `ellis-extrusion-multiplier`

- 在稳定出料后测量
- 避开接缝与角部鼓包，同时单独记录首层影响

### 材料与几何引起的偏差可能需要有范围的补偿。

编号 `fit-compensation` · 依据 `ellis-extrusion-multiplier`

- 比较多个标称尺寸和方向
- 把孔、外轮廓及不同材料的结果分开记录

## 需要试打时

- 使用 fit-clearance 同盘比较标准几何间隙，再在真实装配局部验证
- 从一个校准块得出的结论不能扩写成所有模型都应统一缩放
