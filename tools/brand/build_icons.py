#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Mika authors
"""从一份几何定义生成 Raj 标志(R)的全部资源。

标志:一个大写「R」。左边一根圆角竖杆,右上是一只圆头碗(中间留出镂空的计数器),
碗的右下斜出一根腿伸到基线;三块同向抓并集,镂空处反向抓作减。

改标志只改这里的常量,再跑一遍本脚本,所有地方一起更新:

  app/src/main/res/drawable/r_launcher_foreground.xml    桌面图标前景(自适应图标,也作主题图标的单色层)
  app/src/main/res/values/colors_launcher.xml             桌面图标底色
  app/src/main/res/drawable/ic_notification.xml           通知栏小图标
  app/src/main/res/drawable-nodpi/r_launcher_art.png      App 内的 logo(胶囊、侧栏、欢迎页、关于页)
  docs/media/logo.svg / logo.png                          README 用的圆角方块 logo
  companions/mika/scripts/mika_desk/mika-logo.png          电脑端页面的图标

PNG 需要 Pillow;矢量文件不需要。用法:python3 tools/brand/build_icons.py
"""

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BACKGROUND = "#0B0F14"
MARK = "#F6F4EF"

# 标志在各处占画布宽度的比例
LAUNCHER_LAYER = 0.72   # 自适应图标 108dp 图层;桌面只露中间 72dp,标志留在安全区内
VISIBLE = 0.70          # App 内、README、电脑端:画布就是看得到的区域
NOTIFICATION = 0.82     # 通知图标 24dp 画布


def _rounded(ax, ay, bx, by, r):
    """一个圆角矩形子路径(顺时针)。"""
    return [("L", (ax + r, ay)), ("L", (bx - r, ay)), ("A", (bx - r, ay + r), r, -90, 0),
            ("L", (bx, by - r)), ("A", (bx - r, by - r), r, 0, 90),
            ("L", (ax + r, by)), ("A", (ax + r, by - r), r, 90, 180),
            ("L", (ax, ay + r)), ("A", (ax + r, ay + r), r, 180, 270)]


def r_paths():
    """大写 R 在 1×1 单位框里的子路径。返回 [(role, segments)];role 为 "add"(并)或 "sub"(减)。"""
    # 竖杆
    stem = ("add", _rounded(0.00, 0.00, 0.30, 1.00, 0.06))
    # 右上圆头碗(顺时针)
    bowl = ("add", [("L", (0.26, 0.00)), ("L", (0.54, 0.00)),
                    ("A", (0.54, 0.29), 0.29, -90, 90), ("L", (0.26, 0.58))])
    # 碗里镂空的计数器(逆时针,作减)
    counter = ("sub", [("L", (0.34, 0.13)), ("L", (0.34, 0.45)), ("L", (0.50, 0.45)),
                       ("A", (0.50, 0.29), 0.16, 90, -90), ("L", (0.34, 0.13))])
    # 右下斜腿(顺时针)
    leg = ("add", [("L", (0.24, 0.56)), ("L", (0.58, 0.56)), ("L", (0.86, 1.00)), ("L", (0.60, 1.00))])
    return [stem, bowl, counter, leg]


def mark_paths(canvas, width_frac):
    """把标志缩放并居中放到 canvas×canvas 画布里,返回 [(role, segments)]。"""
    s = canvas * width_frac
    o = (canvas - s) / 2

    def p(pt):
        return (o + pt[0] * s, o + pt[1] * s)

    out = []
    for role, segs in r_paths():
        scaled = []
        for seg in segs:
            if seg[0] == "L":
                scaled.append(("L", p(seg[1])))
            else:
                _, c, rad, a0, a1 = seg
                scaled.append(("A", p(c), rad * s, a0, a1))
        out.append((role, scaled))
    return out


def _n(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _pt(c, rad, a):
    return c[0] + rad * math.cos(math.radians(a)), c[1] + rad * math.sin(math.radians(a))


def path_data(paths):
    """SVG / 安卓矢量图共用的 pathData(忽略 add/sub;安卓默认 nonzero,靠反向抓做镂空)。"""
    out = []
    for _role, sub in paths:
        first = True
        for seg in sub:
            if seg[0] == "L":
                out.append(("M" if first else "L") + f"{_n(seg[1][0])},{_n(seg[1][1])}")
            else:
                _, c, rad, a0, a1 = seg
                if first:
                    x, y = _pt(c, rad, a0)
                    out.append(f"M{_n(x)},{_n(y)}")
                x, y = _pt(c, rad, a1)
                out.append(f"A{_n(rad)},{_n(rad)} 0 0,{1 if a1 > a0 else 0} {_n(x)},{_n(y)}")
            first = False
        out.append("Z")
    return "".join(out)


def polygons(paths, scale=1.0, steps=24):
    """光栅化用:把弧按小段取点,返回 [(role, 点列)]。"""
    polys = []
    for role, sub in paths:
        pts = []
        for seg in sub:
            if seg[0] == "L":
                pts.append(seg[1])
            else:
                _, c, rad, a0, a1 = seg
                for i in range(steps + 1):
                    pts.append(_pt(c, rad, a0 + (a1 - a0) * i / steps))
        polys.append((role, [(x * scale, y * scale) for x, y in pts]))
    return polys


def vector_xml(comment, size_dp, viewport, data, color):
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<!-- {comment}由 tools/brand/build_icons.py 生成,不要手改 -->\n'
            f'<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
            f'    android:width="{size_dp}dp"\n    android:height="{size_dp}dp"\n'
            f'    android:viewportWidth="{viewport}"\n    android:viewportHeight="{viewport}">\n'
            f'    <path\n        android:fillColor="{color}"\n        android:fillType="nonZero"\n        android:pathData="{data}" />\n</vector>\n')


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def raster(px, width_frac, rounded_corner=None, ss=4):
    from PIL import Image, ImageDraw
    n = px * ss
    mask = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(mask)
    for role, poly in polygons(mark_paths(px, width_frac), scale=ss):
        d.polygon(poly, fill=0 if role == "sub" else 255)
    im = Image.new("RGBA", (n, n), rgb(BACKGROUND) + (255,))
    im.paste(Image.new("RGBA", (n, n), rgb(MARK) + (255,)), (0, 0), mask)
    if rounded_corner is not None:
        shape = Image.new("L", (n, n), 0)
        ImageDraw.Draw(shape).rounded_rectangle((0, 0, n - 1, n - 1), rounded_corner * n, fill=255)
        im.putalpha(shape)
    im = im.resize((px, px), Image.LANCZOS)
    return im if rounded_corner is not None else im.convert("RGB")


def write(rel, text):
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    print("wrote", rel)


def main():
    write("app/src/main/res/drawable/r_launcher_foreground.xml",
          vector_xml("桌面图标前景(108dp 自适应图层),也作安卓 13+ 主题图标的单色层。", 108, 108,
                     path_data(mark_paths(108, LAUNCHER_LAYER)), MARK.replace("#", "#FF")))
    write("app/src/main/res/values/colors_launcher.xml",
          '<?xml version="1.0" encoding="utf-8"?>\n<!-- 桌面图标底色;由 tools/brand/build_icons.py 生成 -->\n'
          f'<resources>\n    <color name="mika_launcher_background">{BACKGROUND}</color>\n</resources>\n')
    write("app/src/main/res/drawable/ic_notification.xml",
          vector_xml("通知小图标:Raj 标志;状态栏只显示形状,颜色由系统决定。", 24, 24,
                     path_data(mark_paths(24, NOTIFICATION)), "#FFFFFFFF"))
    corner = 0.225
    write("docs/media/logo.svg",
          '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">\n'
          f'  <rect width="512" height="512" rx="{_n(512 * corner)}" fill="{BACKGROUND}"/>\n'
          f'  <path fill="{MARK}" d="{path_data(mark_paths(512, VISIBLE))}"/>\n</svg>\n')
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("没装 Pillow,跳过 PNG")
        return
    for rel, im in [("app/src/main/res/drawable-nodpi/r_launcher_art.png", raster(512, VISIBLE)),
                    ("docs/media/logo.png", raster(512, VISIBLE, rounded_corner=corner)),
                    ("companions/mika/scripts/mika_desk/mika-logo.png", raster(108, VISIBLE))]:
        im.save(ROOT / rel, optimize=True)
        print("wrote", rel)


if __name__ == "__main__":
    main()
