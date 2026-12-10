# -*- coding: utf-8 -*-
r"""《汉书》四部合订本 + 四份部目录册 + 全书总目册。

严格沿用《史记》已验收的合订铁律（见 史记五部/_build/gen_hebu.py）：
  · 每部一个 document，只留一份导言；各篇取 \maketitle … \end{document} 正文
  · 每篇前显式 \clearpage（否则每衔接少 1 页）
  · 每篇 \maketitle 前重设 \l__zhvt_chapter_title_tl / \l__zhvt_title_display_tl
  · 目录条目内联，tex 自包含；shukou page number chars 5→6（页码通部连续）
  · 目录页用短部名，每篇扉页用本篇篇名

目录体例：一列 = 篇名（书口简称，≤8 字）＋卷次，不列页码（古籍总目体例）。
  《汉书》最长篇名 18 字，全名列装不下 21 字位，故用书口简称；卷次仍具列可查。

用法：
    python gen_hanshu_hebu.py            # 只生成 tex（不编译）
    python gen_hanshu_hebu.py --compile  # 生成 + 串行编译目录册与四部合订
"""
import io
import os
import re
import sys
import json
import shutil
import subprocess

ROOT = r"C:\Users\Administrator\Desktop\LaTex\史记"  # 占位，下面重设
BASE = r"C:\Users\Administrator\Desktop\LaTex\后汉书"
SINGLE = os.path.join(BASE, "后汉书定稿")
OUT = os.path.join(BASE, "后汉书四部")
BUILD = os.path.join(BASE, "_build")
os.makedirs(OUT, exist_ok=True)

XELATEX = r"C:\texlive\2026\bin\windows\xelatex.exe"
if not os.path.exists(XELATEX):
    XELATEX = "xelatex"
for f in ("zhvt-classic.cls", "yshs.png"):
    shutil.copy2(os.path.join(SINGLE, f), os.path.join(BUILD, f))
    shutil.copy2(os.path.join(SINGLE, f), os.path.join(OUT, f))

META = json.load(io.open(os.path.join(BUILD, "houhanshu_meta.json"), encoding="utf-8"))
TPL = os.path.join(SINGLE, META[0]["file"] + ".tex")

# 后汉书三部：纪（卷一上~卷十下，12 分卷）/ 列传（卷十一~卷九十，88 分卷）/ 志（志第一~志第三十，30 卷）
CATS = [
    dict(key="ji", part="纪", title="后汉书十二纪", shukou="十二纪",
         head="后汉书十二纪目录", cat="纪　凡十二卷", a=1, b=12,
         note="凡十二卷　卷一上至卷十下", pdf="后汉书·十二纪"),
    dict(key="zhuan", part="传", title="后汉书八十列传", shukou="八十列传",
         head="后汉书八十列传目录", cat="传　凡八十卷", a=13, b=100,
         note="凡八十卷　卷十一至卷九十", pdf="后汉书·八十列传"),
    dict(key="zhi", part="志", title="后汉书三十志", shukou="三十志",
         head="后汉书三十志目录", cat="志　凡三十卷", a=101, b=130,
         note="凡三十卷　志第一至志第三十", pdf="后汉书·三十志"),
]
SECTIONS = [(1, 12, "纪　凡十二卷"), (13, 100, "传　凡八十卷"),
            (101, 130, "志　凡三十卷")]
ALL = dict(key="all", title="后汉书全书总目", shukou="后汉书总目",
           head="后汉书全书总目", cat="", a=1, b=130,
           note="凡一百三十卷　三部俱备", pdf="后汉书全书总目_一百三十卷")

LEAD, GAP, WIDTH = "2em", "1em", 8


def juan_no(m):
    return re.sub(r"[（(]表略[）)]", "", m["juan"])


def catalog_lines(c, allmode=False):
    g = [m for m in META if c["a"] <= m["no"] <= c["b"]]
    lines = []
    def entry(m):
        nm = m["shukou"] + "　" * (WIDTH - len(m["shukou"]))
        return r"\par\hspace{%s}%s\hspace{%s}%s" % (LEAD, nm, GAP, juan_no(m))
    if allmode:
        for a, b, label in SECTIONS:
            lines.append(r"\par\hspace{%s}%s" % (LEAD, label))
            for m in g:
                if a <= m["no"] <= b:
                    lines.append(entry(m))
    else:
        lines.append(r"\par\hspace{%s}%s" % (LEAD, c["cat"]))
        for m in g:
            lines.append(entry(m))
    lines.append(r"\par\hspace{%s}%s" % (LEAD, c["note"]))
    return lines, g


def head_of(c, is_cat):
    """取母本导言（1..159 行），替换为部名/总目名，合订本另改页码字位"""
    base = io.open(TPL, encoding="utf-8").read()
    head = base[:base.index(r"\maketitle")]
    head = head.replace(r"\title{后汉书}[" + META[0]["shukou"] + "]",
                        r"\title{后汉书}[" + c["shukou"] + "]")
    assert r"\title{后汉书}" in head, "母本 title 行结构已变"
    if not is_cat:
        assert "shukou page number chars = 5" in head
        # ★ 全书统一缩页码（愚大人 2026-11-30 定）：页码原裸 \quad\zhnum 继承正文
        #   27.2pt，比章题 18pt/16pt 大得多，8 字长篇名时挤占书口。改为 16pt +
        #   \vbox{\vskip 10.1pt \hbox to 页码框高{\hfil...\hfil}}：字号缩小、y 中心
        #   543.4 对齐、页码在自身框内居中锁定（试点 x=653.5 稳定不漂移）。
        old_pn = r"\setdynamiccontents * { page~number } { \color{sealbrown} \quad \zhnum { page } }"
        new_pn = (r"\setdynamiccontents * { page~number } { \color{sealbrown} "
                  r"\vbox { \vskip 10.1pt \hbox to \l__zhvt_shukou_page_number_height_dim "
                  r"{ \hfil \fontsize{16pt}{16pt}\selectfont \quad \zhnum { page } \hfil } } }")
        # 幂等：母本（单篇成品）可能已是新串（gen_houhanshu 先跑过），此时跳过
        if old_pn in head:
            head = head.replace(old_pn, new_pn, 1)
        else:
            assert "shukou_page_number_height_dim" in head, "母本页码串既非旧串也非新串"
        # 八十列传合订 1668 页，末页「一千六百六十八」7 字；\quad 前缀占 1 字位
        # → 页码框须 8 字位，否则末字被裁。其余二部（277/397 页）≤6 字位足够。
        is_zhuan = c["pdf"] == "后汉书·八十列传"
        n = 8 if is_zhuan else 6
        head = head.replace("shukou page number chars = 5",
                            "shukou page number chars = %d" % n)
        if is_zhuan:
            # 8 字位后 chapter 框只剩 6 字位（163.3pt），18pt×10 字=180pt 会溢出压页码。
            # 缩到 16pt（仍在愚大人给的 16–19pt 区间），10 字=160pt 恰在框内居中；
            # 换字号须同步换补偿量：16pt→vskip 10.1pt。
            head = head.replace(r"\vskip 8.2pt", r"\vskip 10.1pt")
            head = head.replace(r"\fontsize{18pt}{18pt}", r"\fontsize{16pt}{16pt}")
    return head


def inject(c, lines, inline):
    body = (r"""\ExplSyntaxOn
\tl_set:Nn \l__zhvt_chapter_title_tl { %s }
\ExplSyntaxOff
\RenewDocumentCommand \tableofcontents { }
  {
    \clearpage
    %s
%s
    \clearpage
  }
""" % (c["shukou"], c["head"],
       "\n".join(lines) if inline else r"\input { contents_%s.tex }" % c["key"]))
    return body


def make_catalog_tex(c):
    lines, g = catalog_lines(c, allmode=(c["key"] == "all"))
    cf = "contents_%s.tex" % c["key"]
    io.open(os.path.join(BUILD, cf), "w", encoding="utf-8", newline="").write(
        "\n".join(lines) + "\n")
    head = head_of(c, True).replace(r"\begin{document}",
                                    inject(c, lines, False) + "\n" + r"\begin{document}", 1)
    tex = head + "\n\\gridall\n\\tableofcontents\n\\end{document}\n"
    fn = os.path.join(BUILD, "ml_%s.tex" % c["key"])
    io.open(fn, "w", encoding="utf-8", newline="").write(tex)
    # 交付版 tex：input 改指向同目录条目文件
    dtex = tex.replace(cf, "目录_%s_条目.tex" % c["title"])
    io.open(os.path.join(OUT, "目录_" + c["title"] + ".tex"), "w",
            encoding="utf-8", newline="").write(dtex)
    io.open(os.path.join(OUT, "目录_%s_条目.tex" % c["title"]), "w",
            encoding="utf-8", newline="").write("\n".join(lines) + "\n")
    return fn, cf, lines


def make_hebu_tex(c):
    lines, g = catalog_lines(c, allmode=False)
    head = head_of(c, False).replace(
        r"\begin{document}", inject(c, lines, True) + "\n" + r"\begin{document}", 1)
    bodies = []
    for m in g:
        t = io.open(os.path.join(SINGLE, m["file"] + ".tex"), encoding="utf-8").read()
        body = t[t.index(r"\maketitle"):t.index(r"\end{document}")].rstrip()
        pn = m["shukou"]
        # ★ 扉页大字超长（愚大人 2026-11-30 指出）：\title 第三参数比例默认 3，
        #   大字 = 27.2pt×3 = 81.6pt，7 字正好装满版心，8 字冲出天头地脚。
        #   按字数动态降比例：N≥8 时 ratio = 3×7/N，使 N 字恰装版心（80% 留安全边）。
        n_chars = len(pn)
        ratio = "3" if n_chars <= 7 else "%.4f" % (3.0 * 7.0 / n_chars)
        fix = (r"\ExplSyntaxOn" + "\n"
               + r"\tl_set:Nn \l__zhvt_chapter_title_tl { " + pn + " }\n"
               + r"\tl_set:Nn \l__zhvt_title_display_tl { " + pn + " }\n"
               + r"\fp_set:Nn \l__zhvt_title_display_ratio_fp { " + ratio + " }\n"
               + r"\ExplSyntaxOff" + "\n")
        bodies.append("%% ===== 卷%3d　%s　书口/扉页篇名=%s =====" % (m["no"], m["title"], pn)
                      + "\n\\clearpage\n" + fix + body)
    tex = (head + "\n\\gridall\n\\tableofcontents\n\n"
           + "\n\n".join(bodies) + "\n\n\\end{document}\n")
    fn = os.path.join(OUT, c["pdf"] + ".tex")
    io.open(fn, "w", encoding="utf-8", newline="").write(tex)
    return fn, g


def compile(job, texfn, cwd=BUILD):
    for ext in ("aux", "out", "toc"):
        p = os.path.join(cwd, job + "." + ext)
        if os.path.exists(p):
            io.open(p, "w", encoding="utf-8").close()
    r = subprocess.run([XELATEX, "-jobname", job, "-interaction=nonstopmode",
                        "-halt-on-error", os.path.basename(texfn)],
                       cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = r.stdout.decode("utf-8", errors="replace")
    io.open(os.path.join(BUILD, job + ".log"), "w", encoding="utf-8").write(log)
    pdf = os.path.join(cwd, job + ".pdf")
    miss = len(re.findall("Missing character", log))
    return r.returncode == 0 and os.path.exists(pdf), miss, pdf


def main():
    do_compile = "--compile" in sys.argv
    print("== 生成 tex ==")
    for c in CATS + [ALL]:
        fn, cf, lines = make_catalog_tex(c)
        print("  目录册 %-12s %3d 列  %s" % (c["title"], len(lines), os.path.basename(fn)))
    for c in CATS:
        fn, g = make_hebu_tex(c)
        print("  合订本 %-12s %3d 篇  %.1f KB" %
              (c["pdf"], len(g), os.path.getsize(fn) / 1024))
    if not do_compile:
        print("\n（仅生成 tex；加 --compile 启动编译）")
        return
    print("\n== 编译目录册 ==")
    for c in CATS + [ALL]:
        job = "ml_%s" % c["key"]
        fn = os.path.join(BUILD, job + ".tex")
        ok, miss, pdf = compile(job, fn)
        dst = (os.path.join(OUT, ALL["pdf"] + ".pdf") if c["key"] == "all"
               else os.path.join(OUT, "目录_" + c["title"] + ".pdf"))
        if ok:
            shutil.copy2(pdf, dst)
        print("  %-12s 编译:%s 零缺字:%s" % (c["title"], ok, miss == 0), flush=True)
    print("\n== 编译四部合订 ==")
    rep = []
    for c in CATS:
        job = "hb_%s" % c["key"]
        # 合订 tex 在 OUT，复制一份到 BUILD 用 ASCII jobname 编
        src = os.path.join(OUT, c["pdf"] + ".tex")
        tmp = os.path.join(BUILD, job + ".tex")
        shutil.copy2(src, tmp)
        ok, miss, pdf = compile(job, tmp)
        if ok:
            shutil.copy2(pdf, os.path.join(OUT, c["pdf"] + ".pdf"))
        print("  %-12s 编译:%s 零缺字:%s" % (c["pdf"], ok, miss == 0), flush=True)
        rep.append(dict(部=c["pdf"], ok=ok, 零缺字=(miss == 0)))
    json.dump(rep, io.open(os.path.join(BUILD, "_hebu_report.json"), "w",
                           encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
