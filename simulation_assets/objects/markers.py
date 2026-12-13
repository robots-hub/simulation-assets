"""马克笔与方孔盒的 MJCF 生成器。几何输入用 mm，质量用 g，写 XML 时换成 SI。"""
from dataclasses import dataclass
from io import BytesIO
from math import cos, pi, sin
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont


@dataclass(frozen=True)
class Dimensions:
    length: float = 154
    barrel: float = 15
    radius: float = 2
    tip: float = 10
    shoulder: float = 30       # 从细端到笔杆开始变粗处
    taper: float = 1.5
    cap: float = 15
    cap_length: float = 30
    color_band: float = 4
    mass: float = 15.8
    rows: int = 6              # 沿 y
    cols: int = 4              # 沿 x
    pitch: float = 17.65
    hole: float = 16
    grid_height: float = 86   # 从内底到格栅上表面
    grid_depth: float = 5
    wall: float = 1.6
    base: float = 2
    rim: float = 124          # 从内底到开口
    box_mass: float = 105
    friction: float = .55

    def __post_init__(self):
        if not all(np.isfinite(v) and (v >= 0 if k == "radius" else v > 0)
                   for k, v in vars(self).items()):
            raise ValueError("尺寸、质量和摩擦系数须为有限正数，圆角半径可以为零")
        if not all(isinstance(n, int) for n in (self.rows, self.cols)):
            raise ValueError("行列数必须是整数")
        if not (self.tip < self.barrel < self.hole < self.pitch and self.cap < self.pitch):
            raise ValueError("需要细端 < 笔身 < 孔宽 < 节距，且帽宽小于节距")
        if not (2 * self.radius < min(self.tip, self.cap) and
                self.color_band < min(self.shoulder, self.cap_length) and
                self.shoulder + self.taper < self.grid_height < self.length - self.cap_length and
                self.grid_depth < self.grid_height < self.rim < self.length):
            raise ValueError("检查圆角、分段长度、格栅深度与盒口高度")

    def slot(self, index):
        if not 0 <= index < self.cols * self.rows:
            raise ValueError(f"槽位 {index} 越界")
        row, col = divmod(index, self.cols)
        return ((col - (self.cols - 1) / 2) * self.pitch,
                (row - (self.rows - 1) / 2) * self.pitch)


def vec(values):
    return " ".join(f"{n:.10g}" for n in values)


def mm(values):
    return vec(n / 1000 for n in values)


def rgb(color):
    return vec([*(b / 255 for b in bytes.fromhex(color)), 1])


def prism(asset, name, rings, radius):
    """以笔轴为 z。相邻圆角方形截面围成一个凸件，由 MuJoCo 求凸包。"""
    vertices = []
    for z, width in rings:
        h = width / 2 - radius
        for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for i in range(5 if radius else 1):
                a = (k + i / 4) * pi / 2
                vertices.extend((sx*h + radius*cos(a), sy*h + radius*sin(a), z))
    ET.SubElement(asset, "mesh", name=name, vertex=mm(vertices), smoothnormal="false")


def paint(asset, files, name, text, color, size=(128, 128)):
    """原创端面和侧面印字。贴图不参与碰撞或惯量计算。"""
    if not isinstance(text, str) or not text.strip() or len(color) != 6:
        raise ValueError("色号须为非空字符串，颜色须为六位十六进制 RGB")
    im = Image.new("RGB", size, "#" + color)
    w, h = size
    draw = ImageDraw.Draw(im)
    r, g, b = im.getpixel((0, 0))
    ink = "#182033" if .299*r + .587*g + .114*b > 145 else "white"
    font = ImageFont.load_default(size=int(min(h * .84, w * 1.37 / len(text))))
    draw.text((w/2, h/2), text, fill=ink, font=font, anchor="mm", stroke_width=1)
    stream = BytesIO()
    im.save(stream, format="PNG")
    files[name + ".png"] = stream.getvalue()
    ET.SubElement(asset, "texture", type="2d", name=name, file=name + ".png")
    ET.SubElement(asset, "material", name=name, texture=name, specular=".08")


def visual(body, pos, size, **kwargs):
    return ET.SubElement(body, "geom", type="box", pos=mm(pos),
                         size=mm(np.array(size) / 2), **{"class": "decor"}, **kwargs)


def define_assets(root, dims, files):
    asset = root.find("asset")
    defaults = root.find("default")
    for cls, attrs in (
        ("decor", dict(group="2", contype="0", conaffinity="0", density="0")),
        ("contact", dict(group="3", contype="4", conaffinity="7", condim="4",
                         friction=f"{dims.friction} 0.0004 0.00001", solref=".0025 1",
                         solimp=".95 .99 .0003", rgba="0 0 0 0")),
    ):
        default = ET.SubElement(defaults, "default", {"class": cls})
        ET.SubElement(default, "geom", **attrs)

    d = dims
    for name, width, length in [
        ("fine", d.tip, d.shoulder), ("body", d.barrel, d.length-d.cap_length-d.shoulder-d.taper),
        ("cap", d.cap, d.cap_length), ("line", d.cap + .08, .68),
    ]:
        prism(asset, name, [(0, width), (length, width)], d.radius)
    for name, width, length in [("small", d.tip, d.shoulder), ("large", d.cap, d.cap_length)]:
        prism(asset, name + "_white", [(0, width), (length-d.color_band, width)], d.radius)
        prism(asset, name + "_ink", [(0, width), (d.color_band*.8, width),
                                     (d.color_band, width-.7)], min(d.radius, (width-.8)/2))
    prism(asset, "shoulder", [(0, d.tip), (d.taper, d.barrel)], d.radius)
    paint(asset, files, "print", "<   DUAL    /    MARKER   >", "f8f8f6", (768, 82))
    paint(asset, files, "brand", "S T U D I O", "284a6c", (460, 92))


def marker(world, asset, files, d, name, code, color, position, quat):
    """position 是笔几何中点。所有分段共用一个自由关节。"""
    paint(asset, files, name, code, color)
    pen = ET.SubElement(world, "body", name=name, pos=mm(position), quat=vec(quat))
    ET.SubElement(pen, "freejoint", name=name + "_free")
    bottom = -d.length / 2
    top = -bottom
    seam = top - d.cap_length
    shoulder = bottom + d.shoulder
    # 仅用等效方柱估算惯量。与视觉件数量和凸包是否重叠无关。
    mass = d.mass / 1000
    ix = mass * (d.length**2 + d.barrel**2) / 12e6
    iz = mass * d.barrel**2 / 6e6
    ET.SubElement(pen, "inertial", pos="0 0 0", mass=str(mass), diaginertia=vec((ix, ix, iz)))
    white = rgb("f8f8f6")

    def piece(mesh, z, tint=white, flip=False, collision=False):
        cls = "contact" if collision else "decor"
        attrs = {"name": name + "_" + mesh} if collision else {"rgba": tint}
        ET.SubElement(pen, "geom", {"class": cls}, type="mesh", mesh=mesh,
                      pos=mm((0, 0, z)), quat="0 1 0 0" if flip else "1 0 0 0", **attrs)

    for mesh, z in [("fine", bottom), ("shoulder", shoulder),
                    ("body", shoulder+d.taper), ("cap", seam)]:
        piece(mesh, z, collision=True)
    piece("body", shoulder+d.taper)
    piece("shoulder", shoulder)
    piece("line", seam-.34, rgb("505763"))
    for side, sign, width, start in [("small", -1, d.tip, shoulder), ("large", 1, d.cap, seam)]:
        end = sign * top
        piece(side + "_white", start, flip=sign < 0)
        piece(side + "_ink", end - sign*d.color_band, rgb(color), flip=sign < 0)
        label = width * .81
        visual(pen, (0, 0, end + sign*.025), (label, label, .05),
               material=name, quat="0 1 0 0" if sign < 0 else "1 0 0 0")
        ET.SubElement(pen, "site", name=name + "_" + side, pos=mm((0, 0, end)),
                      size=".0001", rgba="0 0 0 0")
    span = min(58, .85*(seam - shoulder - d.taper))
    visual(pen, (d.barrel/2+.02, 0, (seam+shoulder+d.taper)/2), (span, min(5, span/10), .04),
           material="print", quat=".70710678 0 .70710678 0")


def organizer(world, d, center, yaw, movable):
    """盒局部 z=0 在桌面。薄格栅以下留空，隔条相交处不重复生成碰撞。"""
    box = ET.SubElement(world, "body", name="case", pos=mm((*center, 0)),
                        quat=vec((cos(yaw/2), 0, 0, sin(yaw/2))))
    w, l = d.cols*d.pitch, d.rows*d.pitch
    t, b, h = d.wall, d.base, d.rim
    if movable:
        ET.SubElement(box, "freejoint", name="case_free")
        mass = d.box_mass/1000
        inertia = mass/12e6 * np.array([l*l+h*h, w*w+h*h, w*w+l*l])
        ET.SubElement(box, "inertial", mass=str(mass), pos=mm((0, 0, b+h*.45)),
                      diaginertia=vec(inertia))
    shell = ".77 .87 .91 .44"
    lip = ".74 .84 .90 .82"

    def part(name, pos, size, color=lip):
        ET.SubElement(box, "geom", {"class": "contact"}, name=name, type="box",
                      pos=mm(pos), size=mm(np.array(size)/2))
        visual(box, pos, size, rgba=color)

    part("bottom", (0, 0, b/2), (w+2*t, l+2*t, b))
    for sign in (-1, 1):
        x, y = sign*(w+t)/2, sign*(l+t)/2
        part(f"wall_x{sign}", (x, 0, b+h/2), (t, l+2*t, h), shell)
        part(f"wall_y{sign}", (0, y, b+h/2), (w, t, h), shell)
        visual(box, (x, 0, b+h-2), (t+.9, l+2*t, 4), rgba=lip)
        visual(box, (0, y, b+h-2), (w, t+.9, 4), rgba=lip)

    # 内壁与最外一排孔之间留半根筋宽，所有孔的两向净宽相同。
    rib = d.pitch - d.hole
    z = b + d.grid_height - d.grid_depth/2
    for i in range(d.cols + 1):
        width = rib/2 if i in (0, d.cols) else rib
        x = np.clip(i*d.pitch-w/2, -(w-width)/2, (w-width)/2)
        part(f"grid_x{i}", (x, 0, z), (width, l, d.grid_depth))
    for j in range(d.rows + 1):
        width = rib/2 if j in (0, d.rows) else rib
        y = np.clip(j*d.pitch-l/2, -(l-width)/2, (l-width)/2)
        for i in range(d.cols):
            x = d.slot(i)[0]
            part(f"grid_y{j}_{i}", (x, y, z), (d.hole, width, d.grid_depth))

    # 后翻的开盖占据盒后空间。蓝扣和纸标仅作外观。
    part("lid", (w+t, 0, b+h-t/2), (w, l+2*t, t), shell)
    for sign in (-1, 1):
        part(f"hinge{sign}", (w/2+t, sign*l*.32, b+h-2), (4, l*.14, 4))
    blue = rgb("1479bf")
    front = -w/2-t
    visual(box, (front-2, 0, b+h-5), (4, l*.22, 10), rgba=blue)
    visual(box, (front-.2, 0, b+h*.5), (.4, l*.88, h*.52), rgba=rgb("edf2f2"))
    # 标签局部 x 指向 -y，局部 y 朝上。
    visual(box, (front-.45, 0, b+h*.62), (l*.76, h*.15, .1),
           quat=".5 .5 -.5 -.5", material="brand")
    for i, color in enumerate(("cf3755", "f2843f", "ffc837", "75af45", "137fa2", "664082")):
        visual(box, (front-.45, l*(.325-.13*i), b+h*.4), (.1, l*.106, h*.16),
               rgba=rgb(color))
