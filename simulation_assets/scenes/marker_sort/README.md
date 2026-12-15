# 马克笔与方孔笔盒

[场景生成器](scene.py) · [物体模型](../../objects/markers.py) · [回归测试](../../../tests/test_marker_scene.py) · [第三方资料与致谢](../../../THIRD_PARTY_NOTICES.md)

![蓝笔落底、紫笔卡肩、红笔停在隔条上](drops.gif)

在仓库根目录运行以下命令。无需机械臂文件，省略 `--render`、`--gif` 和 `--view` 时也无需图形环境。

```bash
python -m simulation_assets.scenes.marker_sort
python -m simulation_assets.scenes.marker_sort --preset drops
python -m simulation_assets.scenes.marker_sort --preset turn15
python -m simulation_assets.scenes.marker_sort --preset single
```

| 配置 | 场景 |
|---|---|
| [default](configs/default.json) | 4 列 6 行，18 支在盒内，6 支散放 |
| [single](configs/single.json) | 蓝色 62 号笔平放在桌面，空盒和收纳区分居两侧 |
| [drops](configs/drops.json) | 5 列 3 行，7 支已就位。蓝笔对正方孔，紫笔转 45°，红笔正对隔条 |
| [turn15](configs/turn15.json) | 单笔转 15° 后从 9 号孔上方释放，用于比较不同仿真步长 |

在 `out/<配置名>/` 下可以找到初始场景 `scene.xml`、配套贴图、完整参数 `scene.json` 和仿真半秒后的 `state.json`。复制 XML 时请同时复制贴图。

导出文件中的原创模型、场景配置和贴图采用 [CC BY-NC-SA 4.0](../../../LICENSES/CC-BY-NC-SA-4.0.txt)。该许可仅允许非商业使用。分享时请署名、附上许可链接并注明改动。分发改编作品时，请按相同或兼容的许可授权。署名示例见 [LICENSE](../../../LICENSE)。

运行下面的命令可以从导出的配置生成另一套布局。

```bash
python -m simulation_assets.scenes.marker_sort --config out/default/scene.json --seed 13 --movable --out out/variant
```

| 配置项 | 含义 |
|---|---|
| `dims` | [几何和材料参数](../../objects/markers.py)。长度单位 mm，质量单位 g，生成 MJCF 时转换为 SI |
| `dims.cols`、`dims.rows` | 沿盒局部 x 和 y 的格数。槽号从 0 开始，先沿 x 递增，再换行。孔、隔条、盒壁和盖随阵列调整 |
| `dims.pitch`、`dims.hole` | 相邻孔中心距和方孔净宽。隔条宽为两者之差。用 `barrel`、`tip`、`radius` 分别改方杆、细端和圆角 |
| `center`、`yaw` | 盒底中心在桌面的 x、y 坐标和绕 z 轴的角度，默认 (160, −240) mm 和 0°。世界坐标原点在桌面上 |
| `pens` | 每项为印字字符串和六位十六进制 RGB，例如 `["82", "593a82"]`。顺序决定默认槽位，可少于槽数 |
| `loose` | 每项为笔索引、桌面 x、y 和指向大帽的角度。两轴位置和角度分别在 ±3 mm、±3° 内按 `seed` 扰动。清空数组即可取消散笔 |
| `drops` | 每项为笔索引、相对默认孔心的局部 x 和 y 偏移、绕笔轴的角度、细端离格栅的高度。与 `loose` 不能重复。其余笔在内底上方 0.05 mm 处直立释放 |
| `movable` | 默认固定笔盒，设为 true 后笔盒可以滑动或倾覆。盒盖保持打开，与盒身为同一刚体 |
| `goal_mm` | 可选的桌面收纳区，依次为中心 x、y 和宽、长，单位 mm |
| `timestep` | 仿真步长，单位 s，默认 0.0005 |

## 模型参数与适用范围

默认尺寸和质量用于仿真，尚未对整套实物做测量和标定。长度单位为 mm，质量单位为 g。完整参数见[默认配置](configs/default.json)。

| 部件 | 默认参数 |
|---|---|
| 马克笔 | 全长 154，杆宽和大帽宽均为 15，细端宽 10，色带宽 4，质量 15.8 |
| 方孔笔盒 | 孔宽 16，槽距 17.65，格栅上表面距内底 86，盒壁厚 1.6 |
| 接触面 | 笔与盒的滑动摩擦系数均为 0.55，桌面为 0.42 |

笔的局部坐标原点位于几何中心，+z 轴指向大帽。以第 7 号槽位的笔为例，`pen07_small` 和 `pen07_large` 分别标出两端的中心，`pen07_shoulder` 是笔肩的碰撞体。

## 检查落笔结果

运行 `--preset drops` 后，程序会显示每支测试笔的帽面比完全入槽时高出多少。使用 MuJoCo 3.8.1 在 macOS arm64 上仿真 0.5 s 后，蓝笔触底，紫笔的笔肩卡在格栅上，红笔的细端停在隔条上。三支笔的高度差分别为 0.01、55.25 和 86.00 mm。

`turn15` 对仿真步长比较敏感。在同一环境下把步长分别设为 0.25、0.5 和 1 ms，帽面高度差分别为 54.51、54.69 和 0.11 mm。比较不同配置时，请一并记录仿真步长。

## 参考资料与致谢 · References & Acknowledgements

[第三方资料与致谢](../../../THIRD_PARTY_NOTICES.md)列出了相关测量记录、模型资料和 MuJoCo 论文。引用本仓库时请参见[引用说明](../../../README_zh.md#如何引用)。
