+++
category = "support"
aliases = ["支撑", "支撑难拆", "支撑底面", "support"]
materials = ["PLA", "PETG"]
printers = ["any"]
evidence = "reference"
updated_at = "2026-12-01"
sources = ["prusa-support-material", "prusa-per-model", "ellis-cooling"]
+++

# 支撑难拆与接触面粗糙

支撑要兼顾可拆性、接触面质量与模型完整性；先核对实际支撑结构，再比较接触间距和界面设置。

## 如何识别

- 支撑与模型粘得很牢，拆卸时损伤模型
- 支撑容易拆除但接触面下垂或残痕明显

## 先问什么

- 模型与支撑是否使用同一种材料？
- 使用哪一种支撑形式、界面设置与接触间距？
- 是否能改摆放方向或拆分模型来减少该处支撑？

## 先做哪些检查

- 记录支撑拆除前后的照片
- 先决定优先保护外观、装配还是拆卸时间
- 在切片器支持该参数按对象覆盖时才安排同盘不同参数

## 可能原因

### 模型与支撑的接触方式影响拆卸与接触面质量。

编号 `support-contact` · 依据 `prusa-support-material`

- 查看顶接触距离和切片后的实际间隙
- 将同材支撑与专用或可溶支撑分别处理

### 界面层数及结构改变支撑接触面的承托。

编号 `support-interface` · 依据 `prusa-support-material`

- 检查界面是否实际生成
- 固定其他条件比较少量候选

### 朝向、悬垂与狭窄空间使支撑难以取出。

编号 `support-geometry` · 依据 `prusa-support-material`

- 查看拆卸通道与支撑位置
- 比较保留关键形状的局部或一种朝向改动

## 需要试打时

- 使用 support-gap-interface 从基线与少量候选开始；需要时再扩成两因素矩阵
- 候选在真实关键局部复验；不要把可溶支撑的零间隙经验直接用于同材支撑
