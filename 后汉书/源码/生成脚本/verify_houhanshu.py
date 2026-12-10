# -*- coding: utf-8 -*-
"""《汉书》全书验收：130 单篇 + 3 部合订 + 4 目录册（共 137 份 PDF）。

沿用《史记》verify_shukou_color.py 口径：
  书口带 storage y 520..570；小字 x<570、页码 x>=590；
  span color 必须 0x874434、字号 ~17.9、y 中心 543.3、不压页码、
  页码 1..N 连续、书口带以外无棕字、编译日志零 Missing character。
"""
import io
import os
import re
import sys
import glob
import json
import collections
import pymupdf

BASE = r"C:\Users\Administrator\Desktop\LaTex\后汉书"
SINGLE = os.path.join(BASE, "后汉书定稿")
FOUR = os.path.join(BASE, "后汉书四部")
BUILD = os.path.join(BASE, "_build")
SEAL = 0x874434
CN = {'零': 0, '一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
      '六': 6, '七': 7, '八': 8, '九': 9}


def cn2num(s):
    s = s.strip()
    if not s:
        return None
    if '千' in s:
        h, t = s.split('千', 1)
        t = t.lstrip('零')
        return CN.get(h, 1) * 1000 + (cn2num(t) or 0 if t else 0)
    if '百' in s:
        h, t = s.split('百', 1)
        t = t.lstrip('零')
        return CN.get(h, 1) * 100 + (cn2num(t) or 0 if t else 0)
    if '十' in s:
        a, b = s.split('十', 1)
        return (CN.get(a, 1) if a else 1) * 10 + (CN.get(b, 0) if b else 0)
    return CN.get(s) if len(s) == 1 else None


DIGITS = set("零一二三四五六七八九十百千")


def bits(pg):
    """书口章题/页码分类。

    ★ 全书统一缩页码后（2026-11-30），页码 15.9pt 与章题 17.9pt/15.9pt 同量级，
      不能再按字号分；也不能按固定 x（页码 4 字「一百零一」因框内居中起点左移到
      x=588.8，7 字末页更左）。改用内容判据：页码 = 书口带最右侧的连续中文数字串，
      从右往左扫，遇非数字即为章题起点。篇名均以 传/书/纪/上/下/志 结尾，不误切。
    """
    cells, outside = [], []
    for b in pg.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                x0, y0, x1, y1 = s["bbox"]
                t, sz, c = s["text"].strip(), s["size"], s["color"]
                if not t:
                    continue
                if 330 < x0 < 830 and 520 < y0 < 570:
                    cells.append((x0, x1, y0, y1, t, sz, c))
                elif y0 < 500 or y0 > 580:
                    outside.append((x0, y0, t, sz, c))
    cells.sort(key=lambda z: z[0])
    # 从右往左取连续中文数字 = 页码；其余 = 章题
    k = len(cells)
    while (k > 0 and cells[k - 1][4] in DIGITS and len(cells) - k <= 8
           and abs(cells[k - 1][5] - 15.9) < 0.6):  # 页码字号 16pt；章题末字若为数字（五行一）是 17.9pt，不误吞
        k -= 1
    page_cells = cells[k:]
    sm_cells = cells[:k]
    sm = [(c[0], c[1], c[2], c[3], c[4], c[5], c[6]) for c in sm_cells]
    num = [(c[0], c[4], c[5], c[6]) for c in page_cells]
    return sm, num, outside, [c for *_, c in outside]


def check(path, label, stats, bad):
    d = pymupdf.open(path)
    # 七十传合订因页码 8 字位，书口字缩至 16pt（余部 18pt）
    target_sz = 15.9 if "八十列传" in label and "合订" in label else 17.9
    seq = []
    for i in range(len(d)):
        sm, num, outside, ocols = bits(d[i])
        stats["页"] += 1
        seq.append(cn2num("".join(t for _, t, _, _ in sorted(num))))
        if not sm:
            stats["无书口小字"] += 1
            bad.append("%s p%d 无书口小字" % (label, i + 1))
            continue
        for x0, x1, y0, y1, t, sz, c in sm:
            stats["小字"] += 1
            if c != SEAL:
                stats["卷名非棕"] += 1
                bad.append("%s p%d 卷名非棕 %r" % (label, i + 1, t))
            if abs(sz - target_sz) > 0.6:
                stats["字号异常"] += 1
                bad.append("%s p%d 字号 %.1f" % (label, i + 1, sz))
        for x0, t, sz, c in num:
            stats["页码字"] += 1
            if c != SEAL:
                stats["页码非棕"] += 1
                bad.append("%s p%d 页码非棕 %r" % (label, i + 1, t))
            if abs(sz - 15.9) > 0.6:   # ★ 全书统一缩页码：16pt（渲染 15.9）
                stats["页码字号异常"] += 1
                bad.append("%s p%d 页码字号 %.1f" % (label, i + 1, sz))
        for c in ocols:
            if c == SEAL:
                stats["棕色越界"] += 1
                bad.append("%s p%d 正文变棕" % (label, i + 1))
        yc = (min(s[2] for s in sm) + max(s[3] for s in sm)) / 2
        if abs(yc - 543.3) > 1.5:
            stats["未居中"] += 1
            bad.append("%s p%d 书口未居中 %.1f" % (label, i + 1, yc))
        if num and max(s[1] for s in sm) >= min(v[0] for v in num) - 5:
            stats["压页码"] += 1
            bad.append("%s p%d 压页码" % (label, i + 1))
    n = len(d)
    if seq != list(range(1, n + 1)):
        stats["页码不连续"] += 1
        bad.append("%s 页码不连续 首%s 末%s" %
                   (label, seq[:4], seq[-4:]))
    d.close()
    return n


def main():
    meta = json.load(io.open(os.path.join(BUILD, "houhanshu_meta.json"), encoding="utf-8"))
    files = []
    for m in meta:
        p = os.path.join(SINGLE, m["file"] + "_竖排_印章.pdf")
        if os.path.exists(p):
            files.append((p, "单篇·" + m["title"]))
    for f in sorted(glob.glob(os.path.join(FOUR, "后汉书·*.pdf"))):
        files.append((f, "合订·" + os.path.basename(f)[:-4]))
    for f in sorted(glob.glob(os.path.join(FOUR, "目录_*.pdf"))) + \
             sorted(glob.glob(os.path.join(FOUR, "后汉书全书总目*.pdf"))):
        files.append((f, "目录·" + os.path.basename(f)[:-4]))
    stats = collections.Counter()
    bad = []
    pages = collections.Counter()
    for p, lab in files:
        n = check(p, lab, stats, bad)
        key = lab.split("·")[0]
        pages[key] += n
    # 编译日志零缺字
    miss = 0
    for f in glob.glob(os.path.join(BUILD, "compile_logs", "*.log")) + \
             glob.glob(os.path.join(BUILD, "*.log")):
        t = io.open(f, encoding="utf-8", errors="ignore").read()
        miss += len(re.findall("Missing character", t))
    print("=== 《后汉书》全书统一验收 ===")
    print("PDF %d 份 / 页数 %s / 合计 %d 页" %
          (len(files), dict(pages), sum(pages.values())))
    print("span 计数：小字 %d / 页码字 %d" % (stats["小字"], stats["页码字"]))
    print("异常项：", {k: v for k, v in stats.items()
                    if k not in ("页", "小字", "页码字")})
    print("编译日志 Missing character 合计：", miss)
    print("异常明细 %d 条：" % len(bad))
    for x in bad[:20]:
        print("   ❌", x)
    ok = (sum(v for k, v in stats.items() if k not in ("页", "小字", "页码字")) == 0
          and miss == 0 and len(files) >= 137)
    print("\n结论：", "✅ 全书 0 异常" if ok else "⚠ 存在异常，见明细")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
