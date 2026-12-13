# 机器人仿真资产

[English](README.md) · [场景使用说明](simulation_assets/scenes/marker_sort/README.md) · [第三方资料与致谢](THIRD_PARTY_NOTICES.md)

这套 MuJoCo 场景包含方杆马克笔、方孔笔盒和桌面。标准布局中有 18 支笔插在盒里，另外 6 支散放在桌上。可以单独运行，也可以把桌面和物体加入已有的机械臂模型。

![马克笔与方孔笔盒](simulation_assets/scenes/marker_sort/preview.png)

在仓库根目录使用 Python 3.12 运行。

```bash
python -m pip install -r requirements.txt
python -m simulation_assets.scenes.marker_sort --preset drops
python -m unittest discover -s tests
```

把 `drops` 换成 `default`、`single` 或 `turn15`，可以依次查看完整布局、单笔搬运场景或转过 15° 后的落笔过程。程序在 `out/<配置名>/` 下保存 MJCF、贴图、配置和仿真半秒后的状态。只有渲染、录制动图和打开查看器需要图形环境。

在 Python 中调用 [build](simulation_assets/scenes/marker_sort/scene.py) 可以生成独立场景。调用同一模块的 `populate(root, config)` 可以把桌面场景加入已有的 MJCF 模型。机械臂、驱动及关节初值由调用方提供。文档与自制图示的许可范围见 [LICENSE](LICENSE)。

## 如何引用

**作者**  Bo Kang · [robotshub](https://github.com/robots-hub)

如果在研究中使用了这里的仿真资产，请引用 [robotshub Simulation Assets](CITATION.cff)。为方便他人复现实验，建议注明所用的 Git 提交号和场景配置名（例如 `marker_sort/drops`）。如果调整过参数，可以随实验结果一起提供导出的 `scene.json`。
