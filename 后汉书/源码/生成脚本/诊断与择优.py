# -*- coding: utf-8 -*-
"""《后汉书》双版本诊断（2026-11-30）
产出：后汉书双版本诊断清单.csv
"""
import re, csv, io, os
from opencc import OpenCC

BASE = r"C:/git/daizhigev20/史藏/正史"
OUT = r"C:/Users/Administrator/Desktop/LaTex/后汉书/_build"
D_BAI = os.path.join(BASE, "后汉书.txt")
D_SIKU = os.path.join(BASE, "后汉书四库.txt")

t1 = io.open(D_BAI, encoding="utf-8").read()
t2 = io.open(D_SIKU, encoding="utf-8").read()
t2n = OpenCC("t2s").convert(re.sub(r"【[^】]*】", "", t2))

# 解析文件基本属性
def stat(t):
    return {
        "字节": len(t.encode("utf-8")),
        "字符": len(t),
        "汉字": len(re.findall(r"[\u4e00-\u9fff]", t)),
        "行数": t.count("\n") + 1,
        "PUA": len(re.findall(r"[\ue000-\uf8ff]", t)),
    }

s1, s2 = stat(t1), stat(t2)
rows = []
add = lambda *r: rows.append(list(r))
add(["项目", "后汉书.txt（点校本）", "后汉书四库.txt（四库注本）", "择优说明"])
add(["字符数", s1["字符"], s2["字符"], "点校本中等，四库本含注故大"])
add(["汉字数", s1["汉字"], s2["汉字"], "四库本剥注转简后另计"])
add(["PUA私用区", s1["PUA"], s2["PUA"], "点校本无PUA；四库本有，仅校补参照"])
add(["夹注【】", t1.count("【"), t2.count("【"), "四库本李贤注夹注14789处，不入正文"])
add(["□缺字", t1.count("□"), t2.count("□"), "点校本1542缺字，四库本可补"])
add(["**缺数字", t1.count("**"), t2.count("**"), "点校本月份/日期缺数字，四库本可补"])
add(["校改*(原)**[改]*", len(re.findall(r"\*\([^)]*\)\*\*\[[^\]]*\]\*", t1)), 0, "点校本校改标记，取改字"])
add(["衍字*(衍)*", len(re.findall(r"\*\([^)]*\)\*(?!\*)", t1)), 0, "点校本衍字，删除"])
add(["补字*[补]*", len(re.findall(r"\*\[[^\]]*\]\*(?!\*)", t1)), 0, "点校本补字，保留"])
add(["现代标点", "有（，。：；？！“”《》）", "无", "点校本有标点，符合本工程句读体例"])
add(["分段/卷次", "130分卷齐全，段落清晰", "120卷，连写无段", "点校本结构完整"])
add(["论赞", "赞曰97、论曰122", "有（含注）", "随正文，不加述赞页"])
add(["正文取舍", "★骨架", "校补参照", "点校本为骨架，四库本仅补缺字/校改"])

with io.open(os.path.join(OUT, "后汉书双版本诊断清单.csv"), "w", encoding="utf-8-sig", newline="") as f:
    csv.writer(f).writerows(rows)
print("诊断清单已写：后汉书双版本诊断清单.csv (%d 行)" % len(rows))
for r in rows:
    print("  " + " | ".join(str(x)[:28] for x in r))
