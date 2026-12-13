"""导出马克笔桌面场景，模拟释放后 0.5 秒的接触。"""
import argparse
from dataclasses import replace
import json
from pathlib import Path

import mujoco as mj
from PIL import Image

from .scene import Scene, cameras, export, initial, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--config", type=Path, help="复用或修改此前生成的 scene.json")
    source.add_argument("--preset", choices=("default", "single", "drops", "turn15"), default="default")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--seed", type=int, help="散笔布局种子")
    parser.add_argument("--movable", action="store_true", help="允许笔盒滑动或倾覆")
    parser.add_argument("--render", action="store_true", help="保存各相机的 RGB 图像")
    parser.add_argument("--gif", action="store_true", help="保存笔盒侧视慢放动画")
    parser.add_argument("--view", action="store_true", help="打开交互式 MuJoCo 查看器")
    args = parser.parse_args()
    config = Scene.load(args.config) if args.config else Scene.preset(args.preset)
    if args.out is None:
        args.out = Path("out") / (args.config.stem if args.config else args.preset)
    if args.seed is not None:
        config = replace(config, seed=args.seed)
    if args.movable:
        config = replace(config, movable=True)
    model, data = export(config, args.out)
    run(model, data, args.out / "rack.gif" if args.gif else None)
    info = dict(mujoco=mj.__version__, time=data.time, qpos=data.qpos.tolist(), qvel=data.qvel.tolist(),
                ctrl=data.ctrl.tolist(), contacts=data.ncon, cameras=cameras(model, data))
    (args.out / "state.json").write_text(json.dumps(info, indent=2) + "\n")
    print(f"{args.out} · {len(config.pens)} 支笔，{len(config.loose)} 支在盒外，"
          f"仿真 {data.time:.3f} s，{data.ncon} 个接触点")
    for i, *_ in config.drops:
        tip = data.site(f"pen{i:02d}_large").xpos
        case = data.body("case")
        height = (tip - case.xpos) @ case.xmat.reshape(3, 3)[:, 2] * 1000
        excess = height - config.dims.base - config.dims.length
        print(f"槽 {i} · {config.pens[i][0]} 号帽面相对就位高度 {excess:+.2f} mm")
    if args.render:
        with mj.Renderer(model, height=720, width=1280) as renderer:
            for i in range(model.ncam):
                name = model.camera(i).name
                renderer.update_scene(data, camera=name)
                Image.fromarray(renderer.render()).save(args.out / f"{name}.png")
    if args.view:
        import mujoco.viewer as viewer
        viewer.launch(model, initial(model))


if __name__ == "__main__":
    main()
