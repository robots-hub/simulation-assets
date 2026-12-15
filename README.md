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

## Licenses

| Material | License |
|---|---|
| Python code, generators, tests and code examples | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| Original models, scenes, presets and textures, including those in exports | [CC BY-NC-SA 4.0](LICENSES/CC-BY-NC-SA-4.0.txt) |
| Tutorial text and supplied illustrations, including `preview.png` and `drops.gif` | [CC BY-NC-SA 4.0](LICENSES/CC-BY-NC-SA-4.0.txt) |

Apache-2.0 covers the generator code. CC BY-NC-SA 4.0 covers the original asset content, including presets embedded in the code. Robot models you add retain their own licenses.

For commercial use of the assets, contact the rights holder for separate permission. See [LICENSE](LICENSE) for details and a sample credit. The research citation below is optional.

## Citation

**Author**  Bo Kang · [robotshub](https://github.com/robots-hub)

If you use these simulation assets in your research, please cite [robotshub Simulation Assets](CITATION.cff).

```bibtex
@misc{kang2026simulation,
  author       = {Kang, Bo},
  title        = {{robotshub Simulation Assets}},
  year         = {2026},
  howpublished = {\url{https://github.com/robots-hub/simulation-assets}}
}
```

For reproducibility, report the Git commit and scene preset (e.g., `marker_sort/drops`) in your methods section. If you changed the preset, share the exported `scene.json` with your results.
