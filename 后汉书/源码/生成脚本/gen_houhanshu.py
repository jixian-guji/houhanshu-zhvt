# -*- coding: utf-8 -*-
r"""《后汉书》全量排版生成器（2026-11-30，小布丁定稿）

底本：殆知阁《史藏·正史·后汉书.txt》——中华书局点校本电子化（简体、有标点、
      分段、130 分卷齐全、论赞完整），但带校勘符号：
        □     缺字
        **    缺数字（月份/日期）
        *(原)**[改]*  校改（取改字）
        *(衍)*        衍字（删）
        *[补]*        补字（取）
        *小标题*      附传小标题
校勘：四库本《后汉书四库.txt》剥【】夹注、t2s 转简，逐卷对齐补 □/**，
      仅补缺字，不替换正文。
版式：完全复用《史记》母本 五帝本纪.tex 导言 1..159 行（同《汉书》）。

体例（承《汉书》定）：
  1. 标点 A —— 句读归一「。」、引号 ﹁﹂、删书名号括号，与《史记》定稿同规格
  2. 缺字 —— 优先四库本对齐补；补不到的留 □ 并登记校勘清单，绝不臆造
  3. 论赞 —— 赞曰/论曰随正文，不加述赞页（《索隐述赞》为《史记》专属）
  4. 分段 —— 超长行按「。」重切 80~260 字，末段用 \par 收尾
"""
import io, os, re, csv, json, collections
from opencc import OpenCC

SRC = r"C:\git\daizhigev20\史藏\正史\后汉书.txt"
SIKU = r"C:\git\daizhigev20\史藏\正史\后汉书四库.txt"
MOTHER = r"C:\Users\Administrator\Desktop\LaTex\史记\史记定稿\五帝本纪.tex"
ROOT = r"C:\Users\Administrator\Desktop\LaTex\后汉书"
OUT = os.path.join(ROOT, "后汉书定稿")
BUILD = os.path.join(ROOT, "_build")
PILOT = os.path.join(ROOT, "_试点")

cc = OpenCC("t2s")
HAN = re.compile(r"[\u4e00-\u9fff]")


def cn2num(s):
    d = {"零":0,"一":1,"二":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9}
    if s == "十": return 10
    if "十" in s:
        a, _, b = s.partition("十")
        return (d.get(a,1) if a else 1) * 10 + (d.get(b,0) if b else 0)
    return d.get(s, 0)


def parse_toc(lines):
    """目录 130 条：卷一上..卷九十（100 纪传分卷） + 志第一..志第三十"""
    out = []
    for l in lines[2:132]:
        s = l.strip()
        m = re.match(r"^(卷[一二三四五六七八九十百]+[上下]?)\s+(.+)$", s)
        if m:
            out.append({"juan": m.group(1), "title": m.group(2).strip()})
        elif s.startswith("志第"):
            parts = s.split(None, 1)
            juan = parts[0]
            title = parts[1] if len(parts) > 1 else s
            out.append({"juan": juan, "title": title})
    assert len(out) == 130, "目录条数异常 %d" % len(out)
    return out


def parse_volumes(lines, toc):
    """正文卷题：卷一上用「卷一上 光武帝纪第一 上」，其余「后汉书卷X ...」/「后汉书志第X ...」"""
    heads = []
    for i, l in enumerate(lines):
        if i < 132:
            continue
        s = l.strip()
        if (re.match(r"^后汉书卷[一二三四五六七八九十百]+[上下]?\s", s)
                or re.match(r"^后汉书志第[一二三四五六七八九十百]+\s", s)):
            heads.append(i)
    # 卷一上：在目录后、卷一下之前的正文标题
    m = None
    for i, l in enumerate(lines[132:170], start=132):
        if re.match(r"^卷一上\s", l.strip()):
            m = i
            break
    assert m is not None, "未找到正文卷一上标题"
    heads = [m] + heads
    # 点校本正文缺卷四十六「郭陈列传第三十六」整卷（目录有，正文从卷四十五
    # 直接跳到卷四十七）。在 heads 中补一个哨兵：紧接卷四十五正文之后、卷四十七之前。
    # 用行号插入点 = 卷四十五 header 之后的下一段起点（即卷四十五 header 的下一个 head 位置）
    need_46 = len(heads) == 129
    if need_46:
        h45 = next(i for i in heads if "卷四十五" in lines[i])
        idx47 = heads.index(next(i for i in heads if "卷四十七" in lines[i]))
        # 卷四十五正文的赞曰结束处即卷四十六应开始处。四十五正文末行「赞曰…鹯雀。」
        # 找到该赞曰块结束（下一行空行前），作为插入点
        ins = idx47
        for i in range(h45, heads[idx47]):
            if lines[i].strip().startswith("赞曰"):
                # 赞曰可能跨行（下一行续），取到下一个空行或非续行为止
                j = i + 1
                while j < heads[idx47] and lines[j].strip() and not lines[j].strip().startswith("后汉书"):
                    j += 1
                ins = idx47  # 用卷四十七的 header 作为四十五的 end，缺卷从四库取
                break
        heads.insert(ins, -h45)  # 负数哨兵：「缺卷，用四库本补」
    assert len(heads) == 130, "正文卷题数异常 %d" % len(heads)
    vols = []
    for k, h in enumerate(heads):
        # end 取下一个「真实」卷题行（跳过负数哨兵）
        end = len(lines)
        for kk in range(k + 1, len(heads)):
            if heads[kk] > 0:
                end = heads[kk]
                break
        raw = []
        if h < 0:
            # 缺卷：正文从四库本取（在 main 中特判）
            raw = None
        else:
            for l in lines[h + 1:end]:
                s = l.strip()
                if not s:
                    continue
                # 独立篇名行：短行 + 以「第X」结尾（去掉标记后判断）
                tmp = re.sub(r"[\ue000-\uf8ff*]", "", s)
                if len(tmp) <= 34 and re.search(r"第[一二三四五六七八九十百]+[上下]?$", tmp):
                    continue
                raw.append(s)
        t = toc[k]
        vols.append({"no": k + 1, "juan": t["juan"], "title": t["title"], "raw": raw,
                     "is_zhi": t["juan"].startswith("志第")})
    return vols


def siku_missing_volume(title):
    """从四库本取缺失的卷四十六郭陈列传正文（剥注转简，加最小句读）"""
    t = io.open(SIKU, encoding="utf-8").read()
    t = cc.convert(re.sub(r"【[^】]*】", "", t))
    start = t.find("郭陈列传第三十六")
    assert start > 0, "四库本未找到郭陈列传"
    # 正文从「郭躬字仲孙」到「陈宠传」末尾（下一卷「班梁列传第三十七」之前）
    body_start = t.find("郭躬字仲孙", start)
    body_end = t.find("班梁列传第三十七", body_start)
    assert body_start > 0 and body_end > body_start
    seg = t[body_start:body_end]
    # ★ 四库本卷末附「后汉书卷七十六考证」（清代校语：何焯校本云/县字监本误作阳等），
    #   以 ○ 为校勘分隔符。必须整段截掉，否则 ○ 与校语混入正文且 ○ 走 Latin fallback 缺字。
    m = re.search(r"后汉书卷[^\n]*考证", seg)
    if m:
        seg = seg[:m.start()]
    seg = re.sub(r"郭躬传|陈宠传", "", seg)          # 去小标题
    seg = re.sub(r"[\ue000-\uf8ff]", "", seg)        # 去 PUA
    seg = re.sub(r"后汉书卷[^\n]*|列传第三十[^\n]*", "", seg)
    # 四库本无标点：按「。」断句（这里用最小句读，按虚词切分由标点归一处理）
    # 每 60~120 字切一段，段内不强行加句号（保留原连写体例与全书差异）
    seg = re.sub(r"\s+", "", seg)
    chunks = [seg[i:i+160] for i in range(0, len(seg), 160)]
    return [c for c in chunks if c]


def siku_body():
    """四库本剥注转简的纯正文字符流（去标点/空白），用于补缺字"""
    t = io.open(SIKU, encoding="utf-8").read()
    t = re.sub(r"【[^】]*】", "", t)          # 剥李贤注
    t = cc.convert(t)                          # 繁→简
    # 去卷题、标点、空白、PUA
    t = re.sub(r"后汉书(卷|志)[^\n]*", "", t)
    t = re.sub(r"[\ue000-\uf8ff]", "", t)
    return re.sub(r"[^\u4e00-\u9fff□]", "", t)


def resolve_marks(s, log, volno, paraidx):
    """解析点校本校勘符号（顺序关键：长模式优先）"""
    # 1. 校改 *(原)**[改]* → 改字（最长，先处理）
    def sub_fix(m):
        log.append([volno, paraidx, "校改取改字", "(" + m.group(1) + ")→[" + m.group(2) + "]", m.group(2), 1])
        return m.group(2)
    s = re.sub(r"\*\(([^)]{1,12})\)\*\*\[([^\]]{0,12})\]\*", sub_fix, s)
    # 2. 单独括号 *(X)* → 保留 X（四库本核验 109/240 确为正文；点校本此标记
    #    混用「衍字删」与「底本原字」，机器无法逐一判准，一律保留避免丢字，
    #    逐条登记校勘清单供人工校定）
    def sub_del(m):
        log.append([volno, paraidx, "单括号保留·待校", "(" + m.group(1) + ")", m.group(1), 1])
        return m.group(1)
    s = re.sub(r"\*\(([^)]{1,20})\)\*", sub_del, s)
    # 3. 补字 *[补]* → 取
    def sub_add(m):
        log.append([volno, paraidx, "校补", "[" + m.group(1) + "]", m.group(1), 1])
        return m.group(1)
    s = re.sub(r"\*\[([^\]]{1,20})\]\*", sub_add, s)
    # 4. 附传小标题 *...*（成对单星，非校勘）：删除，登记
    def sub_title(m):
        log.append([volno, paraidx, "附传小标题", m.group(1), "（删）", 1])
        return ""
    s = re.sub(r"\*([^*\n]{2,30})\*(?!\*)", sub_title, s)
    # 5. 缺数字 ** → □；残余孤立星号 → 删
    s = s.replace("**", "□").replace("*", "")
    return s


def build_gap_map(dvol, siku_stream):
    """锚点分段对齐：给核心字符流 dvol 中每个 □ 位置算出四库本补字。
    返回 {index: 补字}。"""
    import difflib
    anchors = [(0, 0)]
    sp = 0
    for i in range(0, len(dvol) - 60, 900):
        frag = dvol[i:i+40].replace("□", "")[:24]
        if len(frag) < 16:
            continue
        j = siku_stream.find(frag, sp)
        if j < 0:
            j = siku_stream.find(frag, max(0, sp - 3000))
        if j >= 0:
            anchors.append((i, j))
            sp = j + 24
    gaps = {}
    for a in range(len(anchors) - 1):
        i1, s1 = anchors[a]
        i2, s2 = anchors[a + 1]
        if i2 <= i1:
            continue
        du = dvol[i1:i2]
        su = siku_stream[s1:s2 + 100]
        sm = difflib.SequenceMatcher(None, du, su, autojunk=False)
        for tag, x1, x2, y1, y2 in sm.get_opcodes():
            if "□" not in du[x1:x2]:
                continue
            if (tag in ("equal", "replace")) and (x2 - x1) == (y2 - y1):
                for k in range(x1, x2):
                    if du[k] == "□" and k < len(su) and y1 + (k - x1) < len(su):
                        cand = su[y1 + (k - x1)]
                        if HAN.match(cand):
                            gaps[i1 + k] = cand
    return gaps


def fill_gaps_stream(resolved_lines, sk, log, volno, logger_start):
    """对一卷已解析的多行文本补 □：拼核心流→建映射→回填。
    sk 为四库全文字符流（含全局指针 pointer 由调用方维护）。"""
    # 拼核心流并记录每个核心字符的 (行号, 列号)
    core_chars = []
    pos_map = []
    for li, line in enumerate(resolved_lines):
        for ci, ch in enumerate(line):
            if HAN.match(ch) or ch == "□":
                core_chars.append(ch)
                pos_map.append((li, ci))
    dvol = "".join(core_chars)
    n_gap = dvol.count("□")
    if n_gap == 0:
        return resolved_lines
    gaps = build_gap_map(dvol, sk)
    # 回填
    lines = [list(x) for x in resolved_lines]
    for idx, ch in gaps.items():
        if idx >= len(pos_map):
            continue
        li, ci = pos_map[idx]
        lines[li][ci] = ch
        log.append([volno, "·", "缺字补·四库", "□", ch, 1])
    # 未补的登记
    for idx, c in enumerate(dvol):
        if c == "□" and idx not in gaps:
            log.append([volno, "·", "缺字未补", "□", "（保留□）", 1])
    return ["".join(x) for x in lines]


def clean_punct(s):
    """标点归一 A（《史记》定稿逐字同体例）"""
    # ★ 四库本补卷（郭陈列传）带 CJK 扩展 B/C 异体字，源样明体 GenRyuMin2TW-SB 无字形。
    #   映射为源样明体确认有字形的通行字（cmap 已验证 敕/纠/軿 俱在）。
    s = (s.replace("\U00020860", "敕")   # 𠡠 → 敕（敕县/切敕刺史）
           .replace("\U0002B119", "纠")  # 𫄙 → 纠（严加纠罚/纠增旧科）
           .replace("\U0002B40C", "軿"))  # 𫐌 → 軿（朱轩軿马）
    s = s.replace("“", "﹁").replace("”", "﹂").replace("‘", "﹁").replace("’", "﹂")
    s = re.sub(r"[，、﹏﹔﹕﹖﹗﹑,;:!?]", "。", s)   # 含 CJK 兼容区 ﹑(FE51) 源明体无字形
    s = re.sub(r"[《》（）()〈〉【】\[\]]", "", s)
    s = s.replace("々", "")
    # 李贤音注残留（点校本误混入正文的反切注音）：整条删除，登记
    def sub_note(m):
        return ""
    s2 = re.sub(r"[\u4e00-\u9fff□]{1,2}音[\u4e00-\u9fff]{1,6}反", sub_note, s)
    if s2 != s:
        pass  # 音注删除数在 gen 主流程无法追溯段序，统一在校勘清单以类别计数
    s = s2
    s = re.sub(r"。{2,}", "。", s)
    return s.strip()


def tex_safe(s):
    return (s.replace("\\", r"\textbackslash{}").replace("%", r"\%")
             .replace("&", r"\&").replace("#", r"\#").replace("$", r"\$")
             .replace("_", r"\_"))


def split_para(s, target=200):
    if len(s) <= 320:
        return [s]
    units = [u for u in s.split("。") if u]
    out, buf = [], ""
    for u in units:
        t = buf + ("。" if buf else "") + u
        if buf and len(t) > target:
            out.append(buf + "。")
            buf = u
        else:
            buf = t
    if buf:
        out.append(buf + ("。" if not buf.endswith("。") else ""))
    return out


def shukou_name(title):
    # 取篇名前段：「光武帝纪第一上」→「光武帝纪」「皇后纪第十上」→「皇后纪」
    b = re.sub(r"第[一二三四五六七八九十百]+[上下]?$", "", title)
    b = re.sub(r"[（(].*$", "", b)
    if len(b) > 8:
        b = b[:7] + b[-1]
    return b or title[:8]


def make_tex(v, paras):
    head = io.open(MOTHER, encoding="utf-8").read().splitlines(True)
    head = "".join(head[:159])
    head = head.replace(r"\title{史记}[五帝本纪]", r"\title{后汉书}[" + shukou_name(v["title"]) + "]")
    head = head.replace(r"\author{汉·司马迁}", r"\author{南朝宋·范晔}")
    assert r"\title{后汉书}" in head and r"\author{南朝宋·范晔}" in head
    # ★ 全书统一缩页码（愚大人 2026-11-30 定）：裸 \quad\zhnum 继承正文 27.2pt，
    #   比章题 18pt 大得多。改 16pt + \vbox{\vskip 10.1pt\hbox to 页码框高{\hfil...\hfil}}，
    #   y 中心 543.4 对齐、页码在自身框内居中锁定（试点验证位置稳定）。
    old_pn = r"\setdynamiccontents * { page~number } { \color{sealbrown} \quad \zhnum { page } }"
    new_pn = (r"\setdynamiccontents * { page~number } { \color{sealbrown} "
              r"\vbox { \vskip 10.1pt \hbox to \l__zhvt_shukou_page_number_height_dim "
              r"{ \hfil \fontsize{16pt}{16pt}\selectfont \quad \zhnum { page } \hfil } } }")
    assert old_pn in head, "母本页码覆写串结构已变"
    head = head.replace(old_pn, new_pn, 1)
    # 缺字符号 □ (U+25A1) 声明为 CJK 字符，否则走拉丁体 lmroman 报 Missing character
    head = head.replace(r"\begin{document}",
                        "% 缺字符号 □ 声明为 CJK\n\\xeCJKDeclareCharClass{CJK}{\"25A1}\n\\begin{document}", 1)
    juan_full = v["juan"] + "~" + v["title"]
    body = ["\\maketitle\n", "\n", "% 单篇，无多卷目录，不渲染目录页\n", "\n",
            "\\juan{%s}{%s}\n" % (shukou_name(v["title"]), juan_full)]
    for i, t in enumerate(paras):
        tail = r"\par" if i == len(paras) - 1 else r"\\"
        body.append(r"\hspace*{2em}" + t + tail + "\n")
    body.append("\\end{document}\n")
    return head + "\n" + "".join(body)


def main():
    os.makedirs(OUT, exist_ok=True)
    lines = io.open(SRC, encoding="utf-8").read().split("\n")
    toc = parse_toc(lines)
    vols = parse_volumes(lines, toc)
    sk = siku_body()
    log = []
    meta = []
    for v in vols:
        paras, raw_han = [], 0
        raw = v["raw"] if v["raw"] is not None else siku_missing_volume(v["title"])
        # 先整卷解析符号，再整卷补 □（核心流对齐）
        resolved = []
        for pi, s in enumerate(raw):
            raw_han += len(HAN.findall(s))
            resolved.append(resolve_marks(s, log, v["no"], pi + 1))
        resolved = fill_gaps_stream(resolved, sk, log, v["no"], 0)
        for pi, r in enumerate(resolved):
            c = clean_punct(r)
            c = tex_safe(c)
            if not c:
                continue
            for p in split_para(c):
                if p.strip():
                    paras.append(p.strip())
        if not paras:
            paras = ["表略。"]
        joined = "".join(paras)
        fn = v["juan"] + " " + v["title"]
        fn = re.sub(r"[/\\:*?\"<>|]", "", fn).strip()
        io.open(os.path.join(OUT, fn + ".tex"), "w", encoding="utf-8", newline="").write(
            make_tex(v, paras))
        meta.append({"no": v["no"], "juan": v["juan"], "title": v["title"],
                     "shukou": shukou_name(v["title"]), "juan_full": v["juan"] + "~" + v["title"],
                     "file": fn, "paras": len(paras), "han_raw": raw_han,
                     "han_out": len(HAN.findall(joined)), "is_zhi": v["is_zhi"]})
    json.dump(meta, io.open(os.path.join(BUILD, "houhanshu_meta.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    with io.open(os.path.join(BUILD, "后汉书校勘清单.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["卷次", "段序", "类别", "原标记", "回改为", "次数"])
        w.writerows(log)
    print("生成 %d 份 tex → %s" % (len(meta), OUT))
    print("分部: 纪传 %d / 志 %d" % (sum(1 for m in meta if not m["is_zhi"]),
                                    sum(1 for m in meta if m["is_zhi"])))
    print("总段数 %d / 原始汉字 %d / 清洗后汉字 %d" %
          (sum(m["paras"] for m in meta), sum(m["han_raw"] for m in meta),
           sum(m["han_out"] for m in meta)))
    print("校勘清单 %d 条；类别 %s" %
          (len(log), dict(collections.Counter(r[2] for r in log).most_common())))
    print("残留□的 tex 数:", sum(1 for m in meta if "□" in io.open(os.path.join(OUT, m["file"] + ".tex"), encoding="utf-8").read()))
    print("\n抽样:")
    for m in meta[:3] + meta[98:101] + meta[128:130]:
        print("  %3d %-10s %-26s 书口=%-10s 段%3d 字%6d" %
              (m["no"], m["juan"], m["title"], m["shukou"], m["paras"], m["han_out"]))


if __name__ == "__main__":
    main()
