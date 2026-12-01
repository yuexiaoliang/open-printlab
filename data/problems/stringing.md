+++
category = "surface"
aliases = ["拉丝", "蜘蛛网", "漏料", "stringing"]
materials = ["any"]
printers = ["any"]
evidence = "reference"
updated_at = "2026-12-01"
sources = ["prusa-stringing", "ellis-retraction", "orca-calibration-guide", "klipper-gcodes"]
+++

# 拉丝与空移漏料

先分清细丝出现的位置和空移路径，再检查温度、回抽与喷嘴残料；仅凭一张照片不能确定原因。

## 如何识别

- 两个分离结构之间出现细丝
- 空移结束附近有小料点或拖痕

## 先问什么

- 机型、喷嘴、耗材与切片器版本是什么？
- 单件也拉丝，还是同盘增加对象后才明显？
- 温度、回抽和材料存放状态最近是否改变？

## 先做哪些检查

- 保存当前工程与原始照片
- 确认喷嘴外侧状态及正确的材料配置
- 先选一个最能区分原因的检查，避免同时改变温度和回抽

## 可能原因

### 当前温度与材料、打印节奏不匹配，空移时更容易漏料。

编号 `stringing-temperature` · 依据 `prusa-stringing`、`orca-calibration-guide`

- 核对所用耗材配置与厂家范围
- 保持回抽不变，对比一个受控温度测试

### 回抽或空移设置不适合当前挤出结构。

编号 `stringing-retraction` · 依据 `prusa-stringing`、`ellis-retraction`

- 查看实际切片的空移与回抽触发位置
- 记录回抽由切片器还是固件控制

### 喷嘴外侧残留材料被拖到模型上。

编号 `stringing-nozzle-residue` · 依据 `prusa-stringing`

- 在适合设备的维护条件下检查喷嘴外侧
- 对照残料出现的位置与照片

## 需要试打时

- 用相同双柱或实际细柱结构进行单变量对照，并固定柱间距离与朝向
- 温度塔与回抽塔不要未经指令检查直接混盘；在同盘中改变共享状态需有明确的切换与复位
