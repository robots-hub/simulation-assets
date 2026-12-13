"""马克笔和方孔笔盒的桌面场景。使用毫米、克和度，生成 MJCF 时转换为 SI。"""
from dataclasses import asdict, dataclass
import json
from math import cos, radians, sin, sqrt
from pathlib import Path
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np
from PIL import Image

from ...objects.markers import Dimensions, define_assets, marker, organizer, vec

PRESETS = Path(__file__).with_name("configs")

# 仅作演示布局。每个元组为印字和近似 sRGB，索引按盒局部 y、x 递增。
PALETTE = (
    ("4", "c32b49"), ("43", "52692f"), ("72", "253586"), ("103", "b67c52"),
    ("6", "de2779"), ("47", "91b532"), ("76", "72b4ea"), ("GG3", "7c928a"),
    ("11", "e12732"), ("48", "bfc63f"), ("82", "593a82"), ("CG9", "465358"),
    ("14", "ef713f"), ("56", "297a48"), ("89", "eb4597"), ("WG8", "49404a"),
    ("22", "f47d19"), ("62", "087daf"), ("91", "6e383f"), ("120", "21242d"),
    ("35", "ffd330"), ("68", "13aa96"), ("98", "49332d"), ("123", "ece435"),
)
# 槽号、桌面中心 x/y (mm)、大帽方向 (°)。其余笔放在对应槽内。
SCATTER = (
    (10, -95, -140, 11), (7, -47, -191, 170), (5, -12, -350, 4),
    (14, -170, -277, 115), (17, -48, -291, 196), (8, -14, -237, -4),
)


@dataclass(frozen=True)
class Scene:
    dims: Dimensions = Dimensions()
    pens: tuple = PALETTE
    loose: tuple = SCATTER
    drops: tuple = ()  # 槽号、相对孔心的 x/y 偏移、轴向转角、细端离格栅的高度
    center: tuple = (160, -240)
    yaw: float = 0
    seed: int = 0
    movable: bool = False
    goal_mm: tuple | None = None  # 可选桌面区域，中心 x/y、宽和长
    timestep: float = .0005

    @classmethod
    def load(cls, path):
        settings = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(dims=Dimensions(**settings.pop("dims", {})), **settings)

    @classmethod
    def preset(cls, name):
        return cls.load(PRESETS / f"{name}.json")


def mark_goal(world, goal_mm):
    """用无碰撞的标记显示桌面收纳区。"""
    cx, cy, width, length = np.asarray(goal_mm) / 1000
    if not np.isfinite(goal_mm).all() or min(width, length) <= 0:
        raise ValueError("收纳区坐标须为有限数，宽和长须为正")
    hx, hy = width / 2, length / 2
    ET.SubElement(world, "site", name="goal", type="box", pos=vec((cx, cy, 0)),
                  size=vec((hx, hy, .0001)), rgba="0 0 0 0")
    for x in (-1, 1):
        for y in (-1, 1):
            for dx, dy, w, h in [(-.007, .003, .013, .003), (.003, -.012, .003, .012)]:
                pos = (cx + x*(hx+dx), cy + y*(hy+dy), .0001)
                ET.SubElement(world, "site", type="box", pos=vec(pos), size=vec((w, h, .0001)),
                              rgba=".29 .46 .62 1")


def studio(root, config, resolution):
    visual = root.find("visual")
    width, height = resolution
    visual.find("global").attrib.update(offwidth=str(width), offheight=str(height), azimuth="132", elevation="-34")
    visual.find("headlight").attrib.update(diffuse=".185 .185 .185", ambient=".51 .51 .51",
                                             specular=".04 .04 .04")
    ET.SubElement(visual, "quality", shadowsize="4096", offsamples="4")
    ET.SubElement(visual, "map", znear=".002", zfar="8", shadowclip=".48")
    ET.SubElement(root.find("asset"), "texture", type="skybox", builtin="gradient",
                  rgb1=".40 .51 .64", rgb2=".21 .28 .36", width="128", height="768")
    world = root.find("worldbody")
    d = config.dims
    cx, cy = np.array(config.center) / 1000
    top = (d.base + d.length) / 1000
    # 俯视范围跟随阵列尺寸，避免格栅转动后切掉边角。
    span = d.pitch * np.hypot(d.rows, d.cols) + 10
    fovy = np.degrees(2*np.arctan(span / 270))
    ET.SubElement(world, "light", type="directional", pos="-.45 -.43 1.4", dir=".38 .34 -1",
                  diffuse=".335 .33 .325", specular=".15 .15 .15")
    ET.SubElement(world, "geom", name="desk", type="box", pos="0 -.16 -.022",
                  size=".72 .58 .022", rgba=".855 .88 .90 1", contype="1", conaffinity="6",
                  friction=".42 .0004 .00001", solref=".0025 1", solimp=".95 .99 .0003")
    for name, pos, target, fovy in [
        ("overview", (-.69, -.78, .65), (.02, -.18, .16), 35),
        ("table", (-.53, -.53, .59), (0, -.216, .04), 35),
        ("caps", (cx, cy, top+.135), (cx, cy, 0), fovy),
        ("rack", (cx-.085, cy-.34, top+.26), (cx, cy, top-.015), 36),
    ]:
        z = np.subtract(pos, target)
        x = np.cross((0, 0, 1), z) if name != "caps" else np.array((1., 0, 0))
        ET.SubElement(world, "camera", name=name, pos=vec(pos), fovy=str(fovy),
                      xyaxes=vec([*x, *np.cross(z, x)]))


def populate(root, config, resolution=(1280, 720)):
    """向现有 MJCF 根节点添加桌面、笔盒、笔和固定相机，返回纹理文件。"""
    d = config.dims
    loose = {i: (x, y, angle) for i, x, y, angle in config.loose}
    drops = {i: (dx, dy, angle, gap) for i, dx, dy, angle, gap in config.drops}
    indices = set(loose) | set(drops)
    if len(indices) != len(config.loose) + len(config.drops) or not indices <= set(range(len(config.pens))):
        raise ValueError("散笔或落笔索引重复或超出笔数")
    if any(gap < 0 for _, _, _, gap in drops.values()):
        raise ValueError("落笔高度不能为负")
    if len(config.pens) > d.rows*d.cols or config.timestep <= 0:
        raise ValueError("笔数不能超过槽数，步长须为正")
    root.find("option").attrib.update(timestep=str(config.timestep), cone="elliptic", impratio="5")
    studio(root, config, resolution)
    world = root.find("worldbody")
    files = {}
    define_assets(root, d, files)
    yaw = radians(config.yaw)
    center = np.array(config.center)
    organizer(world, d, center, yaw, config.movable)
    rotation = np.array([[cos(yaw), -sin(yaw)], [sin(yaw), cos(yaw)]])
    rng = np.random.default_rng(config.seed)
    for i, (code, color) in enumerate(config.pens):
        if i in loose:
            x, y, angle = np.array(loose[i]) + rng.uniform([-3, -3, -3], [3, 3, 3])
            a = radians(angle)/2
            quat = np.array((-sin(a), cos(a), sin(a), cos(a))) / sqrt(2)
            pos = (x, y, max(d.cap, d.barrel)/2 + .25)
        else:
            dx, dy, angle, gap = drops.get(i, (0, 0, 0, 0))
            xy = center + rotation @ (np.array(d.slot(i)) + (dx, dy))
            height = d.grid_height + gap if i in drops else .05
            pos = (*xy, d.base + d.length/2 + height)
            a = (yaw + radians(angle)) / 2
            quat = (cos(a), 0, 0, sin(a))
        marker(world, root.find("asset"), files, d, f"pen{i:02d}", code, color, pos, quat)
    if config.goal_mm is not None:
        mark_goal(world, config.goal_mm)
    return files


def build(config=Scene()):
    """生成独立场景的 XML 和内存纹理。"""
    root = ET.fromstring("""<mujoco model="marker_sort"><compiler angle="radian"/>
        <option integrator="implicitfast"/><visual><global/><headlight/></visual>
        <asset/><default/><worldbody/></mujoco>""")
    files = populate(root, config)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode"), files


def initial(model, key=None):
    data = mj.MjData(model)
    if key is not None:
        mj.mj_resetDataKeyframe(model, data, model.key(key).id)
    mj.mj_forward(model, data)
    if data.ncon:
        contact = min(data.contact, key=lambda c: c.dist)
        if contact.dist < -1e-6:
            names = [model.body(model.geom_bodyid[g]).name for g in contact.geom]
            raise ValueError(f"{names} 初始穿透 {-1000*contact.dist:.3f} mm，请调整布局")
    return data


def export(config, directory, *, builder=build, key=None):
    xml, files = builder(config)
    model = mj.MjModel.from_xml_string(xml, assets=files)
    data = initial(model, key)
    directory.mkdir(exist_ok=True, parents=True)
    (directory / "scene.xml").write_text(xml, encoding="utf-8")
    (directory / "scene.json").write_text(json.dumps(asdict(config), indent=2) + "\n")
    for name, content in files.items():
        (directory / name).write_bytes(content)
    return model, data


def cameras(model, data):
    """与渲染使用同一时刻。旋转矩阵将相机局部向量变换到世界系。"""
    result = {}
    for i in range(model.ncam):
        cam = data.camera(i)
        result[model.camera(i).name] = dict(
            fovy_deg=float(model.cam_fovy[i]), position_m=cam.xpos.tolist(),
            rotation=cam.xmat.reshape(3, 3).tolist())
    return result


def run(model, data, gif=None):
    """仿真半秒。慢放时按仿真时钟采样，不改变步长或物体状态。"""
    steps = round(.5 / model.opt.timestep)
    if gif is None:
        mj.mj_step(model, data, nstep=steps)
        mj.mj_forward(model, data)
        return
    frames = []
    previous = 0
    with mj.Renderer(model, height=450, width=800) as renderer:
        for step in np.linspace(0, steps, 51).round().astype(int):
            if step > previous:
                mj.mj_step(model, data, nstep=int(step - previous))
                mj.mj_forward(model, data)
            renderer.update_scene(data, camera="rack")
            frames.append(Image.fromarray(renderer.render()))
            previous = step
    frames[0].save(gif, save_all=True, append_images=frames[1:], loop=0,
                   duration=[500] + [50] * (len(frames)-2) + [500])
