# Simulation Assets

[中文](README_zh.md) · [Scene guide](simulation_assets/scenes/marker_sort/README.md) · [References](THIRD_PARTY_NOTICES.md)

Reusable MuJoCo objects and scenes for robotics. The first collection models square markers, a slotted organizer and a work surface. It runs without a robot model or camera calibration.

![A 24-slot organizer and six loose markers](simulation_assets/scenes/marker_sort/preview.png)

## Run a scene

Use Python 3.12 from the repository root.

```bash
python -m pip install -r requirements.txt
python -m simulation_assets.scenes.marker_sort --preset drops
python -m unittest discover -s tests
```

Choose `default` for the full layout, `single` for a single marker and a taped target, `drops` for three contact outcomes, or `turn15` for a timestep sensitivity test. Each run exports MJCF, textures, configuration and the state after 0.5 s to `out/<preset>/`. Only `--render`, `--gif` and `--view` require graphics.

## Use from Python

```python
import mujoco as mj
from simulation_assets.scenes.marker_sort.scene import Scene, build, initial

xml, textures = build(Scene.preset("single"))
model = mj.MjModel.from_xml_string(xml, assets=textures)
data = initial(model)
```

To add the tabletop to a robot, call `populate(root, config)` on an MJCF root with compiler angles in radians and the same base elements as [build](simulation_assets/scenes/marker_sort/scene.py). Pass the returned texture dictionary to MuJoCo. The caller supplies the robot, its actuators and its initial joint configuration. The [object generator](simulation_assets/objects/markers.py) accepts dimensions in millimetres and masses in grams. MJCF output uses SI units.

See [LICENSE](LICENSE) for documentation and illustrations. No software license is granted by that document.

## Citation

**Author**  Bo Kang · [robotshub](https://github.com/robots-hub)

If you use these assets in your research, please cite [robotshub Simulation Assets](CITATION.cff). For reproducibility, include the commit you used and the scene preset, such as `marker_sort/drops`. If you changed the preset, share the exported `scene.json` with your results.
