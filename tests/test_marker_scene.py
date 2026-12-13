"""只改变释放前的状态，核对实际接触、插入深度和导出结果。"""
from dataclasses import asdict, replace
import json
from pathlib import Path
import tempfile
import unittest

import mujoco as mj
import numpy as np

from simulation_assets.objects.markers import Dimensions
from simulation_assets.scenes.marker_sort.scene import PALETTE, PRESETS, Scene, build, export, initial


def load(config):
    xml, textures = build(config)
    model = mj.MjModel.from_xml_string(xml, assets=textures)
    return model, initial(model)


def settle(model, data, duration=.5):
    mj.mj_step(model, data, nstep=round(duration / model.opt.timestep))
    mj.mj_forward(model, data)
    if np.any(data.warning.number):
        raise AssertionError(data.warning)


def touching(model, data, piece, support):
    for c in data.contact:
        a, b = (model.geom(i).name for i in c.geom)
        if (a == piece and b.startswith(support)) or (b == piece and a.startswith(support)):
            return True
    return False


class MarkerTest(unittest.TestCase):
    def test_presets(self):
        default = json.loads((PRESETS / "default.json").read_text())
        self.assertEqual(default, json.loads(json.dumps(asdict(Scene()))))
        for name in ("default", "single", "drops", "turn15"):
            with self.subTest(preset=name), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                config = Scene.preset(name)
                model, data = export(config, folder)
                self.assertEqual(model.nu, 0)
                self.assertEqual(model.ncam, 4)
                self.assertEqual(model.njnt, len(config.pens))
                restored = mj.MjModel.from_xml_path(str(folder / "scene.xml"))
                np.testing.assert_array_equal(initial(restored).qpos, data.qpos)
                self.assertEqual(build(Scene.load(folder / "scene.json")), build(config))
                settle(model, data)
                if name == "single":
                    np.testing.assert_allclose(model.site("goal").pos[:2], [.24, -.16])
                    np.testing.assert_allclose(model.site("goal").size[:2], [.04, .095])
                    self.assertTrue(touching(model, data, "desk", "pen00_"))

    def test_turn15_release(self):
        # 只固定释放条件。此例对步长敏感，不能把某一档的结局当成通过条件。
        config = Scene.load(PRESETS / "turn15.json")
        model, data = load(config)
        grid = model.geom("grid_x1")
        hole = np.array(config.center) + config.dims.slot(9)
        top = data.geom(grid.id).xpos[2] + grid.size[2]
        np.testing.assert_allclose(data.site("pen00_small").xpos * 1000,
                                   [*hole, top * 1000 + 4], atol=1e-5)
        self.assertAlmostEqual(data.body("pen00").xmat[0], np.cos(np.radians(15)))
        settle(model, data)

    def test_supports(self):
        scene = Scene.load(PRESETS / "drops.json")
        for dt in (.0005, .00025):
            for mass in (15.8, 20):
                with self.subTest(dt=dt, mass=mass):
                    model, data = load(replace(scene, timestep=dt, dims=replace(scene.dims, mass=mass)))
                    self.assertEqual(model.neq, 0)
                    settle(model, data)
                    for i, piece, support, excess in [
                        (5, "fine", "bottom", 0), (7, "shoulder", "grid_", 56),
                        (9, "fine", "grid_", 86),
                    ]:
                        pen = f"pen{i:02d}"
                        self.assertTrue(touching(model, data, pen+"_"+piece, support))
                        z = data.site(pen+"_large").xpos[2] * 1000
                        self.assertAlmostEqual(z - 156, excess, delta=1)
                        self.assertLess(np.linalg.norm(data.joint(pen+"_free").qvel[:3]), .001)

    def test_all_slots(self):
        for movable in (False, True):
            scene = Scene(movable=movable, loose=(),
                          drops=tuple((i, 0, 0, 0, 4) for i in range(24)))
            model, data = load(scene)
            settle(model, data)
            self.assertEqual(model.njnt, 24 + int(movable))
            for i in range(24):
                pen = f"pen{i:02d}"
                self.assertTrue(touching(model, data, pen+"_fine", "bottom"))
                target = np.array(scene.center) + scene.dims.slot(i)
                np.testing.assert_allclose(data.site(pen+"_small").xpos * 1000,
                                           [*target, scene.dims.base], atol=.5)

    def test_neighbor(self):
        scene = Scene(pens=PALETTE[:2], loose=(), drops=((0, 2.4, 0, 0, 10),))
        model, data = load(scene)
        data.joint("pen00_free").qvel[0] = .05
        for _ in range(40):
            mj.mj_step(model, data)
            if touching(model, data, "pen01_cap", "pen00_"):
                return
        self.fail("侧向移动的笔没有碰到邻笔")

    def test_geometry_and_layout(self):
        dims = Dimensions(cols=2, rows=2, radius=0, pitch=19, hole=17, barrel=14, length=160)
        model, data = load(Scene(dims=dims, yaw=30, loose=(),
                                 pens=(("B7", "1570c5"),), drops=((0, 0, 0, 0, 4),)))
        settle(model, data)
        self.assertTrue(touching(model, data, "pen00_fine", "bottom"))
        self.assertAlmostEqual(data.site("pen00_large").xpos[2], .162, delta=.0005)
        with self.assertRaises(ValueError):
            Dimensions(hole=15)
        with self.assertRaisesRegex(ValueError, "穿透"):
            load(Scene(loose=((0, 0, -250, 0), (1, 0, -250, 0))))

    def test_seed(self):
        def positions(seed):
            _, data = load(Scene(seed=seed))
            return data.qpos.copy()

        np.testing.assert_array_equal(positions(3), positions(3))
        self.assertFalse(np.array_equal(positions(3), positions(4)))
