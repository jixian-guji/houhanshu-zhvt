# -*- coding: utf-8 -*-
"""生成《后汉书》篇目总表 CSV：卷次／部／篇名／书口名／单篇页数／合订本起止页。"""
import io
import os
import csv
import json
import collections
import pymupdf

BASE = r"C:\Users\Administrator\Desktop\LaTex\后汉书"
SINGLE = os.path.join(BASE, "后汉书定稿")
FOUR = os.path.join(BASE, "后汉书四部")
BUILD = os.path.join(BASE, "_build")
meta = json.load(io.open(os.path.join(BUILD, "houhanshu_meta.json"), encoding="utf-8"))

PARTS = [(1, 12, "纪", "后汉书·十二纪"), (13, 100, "传", "后汉书·八十列传"),
         (101, 130, "志", "后汉书·三十志")]
CATS = {"后汉书·十二纪": "目录_后汉书十二纪.pdf",
        "后汉书·八十列传": "目录_后汉书八十列传.pdf",
        "后汉书·三十志": "目录_后汉书三十志.pdf"}

rows = []
for a, b, part, hebu in PARTS:
    cat = os.path.join(FOUR, CATS[hebu])
    catpages = pymupdf.open(cat).page_count if os.path.exists(cat) else 0
    cursor = catpages + 1
    for m in meta[a - 1:b]:
        sp = os.path.join(SINGLE, m["file"] + "_竖排_印章.pdf")
        n = pymupdf.open(sp).page_count if os.path.exists(sp) else 0
        rows.append([m["no"], m["juan"], part, m["title"], m["shukou"],
                     m["paras"], m["han_out"], n, hebu,
                     "%d–%d" % (cursor, cursor + n - 1) if n else "",
                     m["file"] + "_竖排_印章.pdf"])
        cursor += n
    print("%-12s 目录%d页 + 单篇%d页 = 合计%d页" %
          (hebu, catpages, cursor - catpages - 1, cursor - 1))

out = os.path.join(FOUR, "后汉书篇目总表_一百三十卷.csv")
with io.open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["卷次", "卷号", "部", "篇名", "书口名", "段数", "汉字数",
                "单篇页数", "合订本", "合订起止页", "单篇PDF"])
    w.writerows(rows)
print("\n写出", out, len(rows), "条")
print("分部:", dict(collections.Counter(r[2] for r in rows)))
