# -*- coding: utf-8 -*-
"""把《大乘起信论》md 母本编译成单文件 HTML 阅读版（无外链、无第三方库）。
用法：python3 scripts/build_html.py
输入：book/润泽说-道可道之起信论·通释.md
输出：book/起信论·阅读版.html

骨架期说明：卷次映射（本论一卷七节，不按卷分组）、主线索引 LINE_MAP、
图注 FIG_CAP 随母本节次成型逐项补入；管线对「无节 / 无图」均容错。
"""
import pathlib, re, subprocess, sys, urllib.parse, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import daokedao_book as kit

ROOT = pathlib.Path(__file__).resolve().parent.parent
BOOK = ROOT / "book"
MD = BOOK / "润泽说-道可道之起信论·通释.md"
OUT = BOOK / "起信论·阅读版.html"
TMP = pathlib.Path("/tmp/qixinlun_src.md")
BODY_TMP = pathlib.Path("/tmp/qixinlun_body.html")

# ---------- 节号 / 卷次映射（本论一卷，不按卷分组） ----------
_CN = {'零':0,'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}
def cn2num(s):
    if '十' in s:
        a,b = s.split('十')
        return (_CN[a] if a else 1)*10 + (_CN[b] if b else 0)
    return _CN[s]

VOL_RANGES = []   # 起信论一卷七节，目录走扁平列表 + 主线导航
def vol_of(n):
    return ''

# ---------- 主线索引：节号 -> (主线, 定位导语) ----------
LINE_ORDER = ["立纲", "显义", "修行"]
LINE_DESC = {
    "立纲": "因缘与立义：归敬造论因缘，立一心二门三大总纲，全论由是而开。",
    "显义": "解释分：开真如生灭二门，辨和合熏习，对治邪执，明发趣道相位次。",
    "修行": "行果与劝修：四信五行、往生方便，结劝持说、利益回向。",
}
LINE_MAP = {
    1: ("立纲", "因缘分：造论因缘，归敬三宝，全论发起之由。"),
    2: ("立纲", "立义分：一法二义，一心二门三大，总摄全论纲要。"),
    3: ("显义", "显示正义：心真如门、心生灭门，真如与生灭和合，无明熏习。"),
    4: ("显义", "对治邪执：离我执、法执，遣除邪见妄执。"),
    5: ("显义", "分别发趣道相：三贤十地，修行位次次第。"),
    6: ("修行", "修行信心分：四信、五行、往生方便，起行入道。"),
    7: ("修行", "劝修利益分：结劝持说，利益回向，流通后世。"),
}

# ---------- 图注字典：key -> (题注, 看图要点) ----------
FIG_CAP = {
    "qx0-cup-pipe": ("图零　杯管相应·二门观路：杯摄真如能容之体，管摄生灭流转之流",
                  "杯喻真如能容之体，管喻生灭流转之流，二器并置，同属一心"),
    "qx1-yinyuan": ("图一　因缘分·造论八因缘：为利他而造论，总摄经义",
                  "总相牌居上，七因缘两列并立，皆为利他"),
    "qx2-liyi": ("图二　立义分·一心二门：一心开真如、生灭二门，三大具足",
                  "一心居中，分真如、生灭二门，下具体、相、用三大"),
    "qx3-zhengyi": ("图三　显示正义·觉与不觉：二门不一不异，无明熏习成流转",
                  "左觉本觉，右不觉三细六粗，中间无明熏、真如熏双向相续"),
    "qx4-xiezhi": ("图四　对治邪执·我法双遣：外破人我、内破法我",
                  "上排五个人我执皆遣除，下法我执一并双破"),
    "qx5-daoxiang": ("图五　发趣道相·三发心递升：修行位次逐级升进",
                  "信成就发心→解行发心→证发心，逐级升进"),
    "qx6-xinxing": ("图六　修行信心·四信五门：信根本佛法宝僧，行施戒忍进止观",
                  "上四点为所信，下五门为能修，止观双行互助相成"),
    "qx7-quanshan": ("图七　劝修利益·持说回向：结劝受持，利益回向流通",
                  "持论修行功德随法性无尽，回向普润一切众生界"),
}

if not MD.exists():
    sys.exit("母本不存在：%s" % MD)
src = MD.read_text(encoding="utf-8")

# ---------- 1) 预处理 ----------
src = re.sub(r"^---\n.*?\n---\n", "", src, count=1, flags=re.S)
src = re.sub(r"## 目录\n.*?\n---\n", "", src, count=1, flags=re.S)
src = src.replace("\n---\n# ", "\n\nSPLIT\n\n# ")
src = re.sub(r"^## ((?:体例[^\n]*|目录|前言)[^\n]*)", r"### \1", src, flags=re.M)
src = re.sub(r"^# (卷第[一二三四五六七八九十]+|后记|附录)", r"## \1", src, flags=re.M)
src = src.replace("\nSPLIT\n", "\n\n---\n")

# ---------- FIG 占位符替换（pandoc 前；无图留占位，不报错） ----------
fig_num, fig_seq, _cur, _cur_figs = {}, {}, None, []
def _flush():
    for i, k in enumerate(_cur_figs, 1):
        fig_seq[k] = i
for _l in src.split("\n"):
    _mh = re.match(r"^## 第([一二三四五六七八九十]+)节", _l)
    if _mh:
        _flush(); _cur_figs = []
        _cur = cn2num(_mh.group(1)); continue
    _ff = re.search(r"<!-- FIG:([\w-]+) -->", _l)
    if _ff:
        k = _ff.group(1)
        fig_num[k] = _cur; _cur_figs.append(k)
_flush()

def _fig(m):
    key = m.group(1)
    svg_path = ROOT / "scripts" / "fig" / f"{key}.svg"
    if not svg_path.exists() or key not in FIG_CAP:
        return ('<figure class="fig"><p class="fig-todo">［图待补：%s］</p></figure>' % key)
    svg = svg_path.read_text(encoding="utf-8")
    cap, note = FIG_CAP[key]
    title = re.sub(r'^图[一二三四五六七八九十百]+[　\s]*', '', cap)
    vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    w, h = (float(vb.group(1)), float(vb.group(2))) if vb else (760, 588)
    pad = h / w * 100
    data = "data:image/svg+xml;utf8," + urllib.parse.quote(svg, safe="")
    bg = ('<div class="fig-bg" style="padding-bottom:%.2f%%;'
          'background-image:url(\'%s\')"></div>' % (pad, data))
    return ('<figure class="fig">%s<figcaption>%s<br><span>%s</span></figcaption></figure>'
            % (bg, title, note))
src = re.sub(r"<!-- FIG:([\w-]+) -->", _fig, src)

# ---------- 名相词条检索索引（md 阶段按节归集，仅收「字源与名相」栏） ----------
sec_order, sec_title, sec_terms = [], {}, {}
sec_line, sec_lead = {}, {}
_cur = None
_in_terms = False
for _line in src.split("\n"):
    _mh = re.match(r"^## (第[一二三四五六七八九十]+节)\s*(.*)", _line)
    if _mh:
        _num = cn2num(_mh.group(1).replace("第", "").replace("节", ""))
        _cur = _num
        _in_terms = False
        sec_order.append(_num)
        sec_title[_num] = _mh.group(2).strip()
        sec_terms.setdefault(_num, [])
        if _num in LINE_MAP:
            sec_line[_num], sec_lead[_num] = LINE_MAP[_num]
        continue
    if _line.startswith("### "):
        _in_terms = ("字源与名相" in _line)
        continue
    _mt = re.match(r"^- \*\*([^*]+)\*\*[:：]", _line)
    if _mt and _cur is not None and _in_terms:
        _term = _mt.group(1).strip()
        if _term not in sec_terms[_cur]:
            sec_terms[_cur].append(_term)

TMP.write_text(src, encoding="utf-8")

# ---------- 2) pandoc ----------
subprocess.run(["pandoc", str(TMP), "-f", "markdown+hard_line_breaks",
                "-t", "html5", "--no-highlight", "-o", str(BODY_TMP)], check=True)
body = BODY_TMP.read_text(encoding="utf-8")

# ---------- 3) 后处理 ----------
body = re.sub(r"<h([23])\s*\n\s*", r"<h\1 ", body)
body = re.sub(r'(<h[23][^>]*>.*?)\n(.*?</h[23]>)', lambda m: m.group(1) + " " + m.group(2), body, flags=re.S)
heads = re.findall(r'<h2 id="([^"]+)"[^>]*>(.*?)</h2>', body, flags=re.S)
sec_id = {}
groups = {name: [] for _, _, name in VOL_RANGES}
wide = []
for hid, raw in heads:
    txt = re.sub(r"<[^>]+>", "", raw).strip()
    txt = re.sub(r"\s+", " ", txt)
    m = re.match(r"^(第[一二三四五六七八九十]+节)\s+(.+)$", txt)
    if m:
        num = cn2num(m.group(1).replace("第", "").replace("节", ""))
        sec_id[num] = hid
        if vol_of(num):
            groups[vol_of(num)].append((hid, m.group(1).replace("第", "").replace("节", ""), m.group(2)))
        else:
            wide.append((hid, txt))
    elif txt.startswith(("卷", "后记", "附录", "考辨", "前言", "体例")):
        wide.append((hid, txt))

# 目录：有卷组按卷折叠，无卷组退化为扁平列表
_grp_html = []
for a, b, name in VOL_RANGES:
    items = groups[name]
    if not items: continue
    lis = "\n".join('<li><a href="#%s"><i>%s</i><span>%s</span></a></li>' % it for it in items)
    _grp_html.append('<details class="vol" open><summary>%s<em>%d–%d</em></summary><ol>%s</ol></details>'
                     % (name, a, b, lis))
grp_html = "\n".join(_grp_html)

# 主线索引（定稿后有内容才出）
line_groups = {k: [] for k in LINE_ORDER}
for num in sec_order:
    ln = sec_line.get(num)
    if not ln or num not in sec_id: continue
    main = ln.split("·")[0]
    if main in line_groups:
        line_groups[main].append((sec_id[num], num, sec_title[num]))
_line_html = []
for k in LINE_ORDER:
    items = line_groups[k]
    if not items: continue
    lis = "\n".join('<li><a href="#%s"><i>%d</i><span>%s</span></a></li>' % (h, n, t) for h, n, t in items)
    _line_html.append('<details class="vol linevol" open><summary>%s<em>%d 节</em></summary>'
                      '<p class="ldesc">%s</p><ol>%s</ol></details>' % (k, len(items), LINE_DESC[k], lis))
line_nav = ('<div class="line-nav"><p class="line-head">循主线读</p>' + "\n".join(_line_html) + "</div>") if _line_html else ""

# 无卷组时，节题与宽条目并入扁平列表
_flat = [w for w in wide]
for num in sec_order:
    if num in sec_id and vol_of(num) == '':
        _flat.append((sec_id[num], "第%d节　%s" % (num, sec_title.get(num, ""))))
wide_html = "\n".join('<li class="wide"><a href="#%s"><i>·</i><span>%s</span></a></li>' % w for w in _flat)
nav = grp_html + ("\n" + line_nav if line_nav else "") + ('\n<ol class="wide-list">%s</ol>' % wide_html if wide_html else "")

# 名相检索索引
_index, _seen = [], set()
for num in sec_order:
    for term in sec_terms.get(num, []):
        k = (num, term)
        if k in _seen: continue
        _seen.add(k)
        _index.append({"t": term, "s": sec_title.get(num, ""), "href": "#" + sec_id.get(num, "")})
INDEX_JSON = json.dumps(_index, ensure_ascii=False)

def part(m):
    hid, txt = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
    m2 = re.match(r"^(第[一二三四五六七八九十]+节)\s+(.+)$", txt)
    if not m2: return m.group(0)
    num = cn2num(m2.group(1).replace("第", "").replace("节", ""))
    line = sec_line.get(num, "")
    lead = sec_lead.get(num, "")
    tag = '<span class="ltag">%s</span>' % line if line else ""
    head = ('<h2 class="part" id="%s"><span class="pn">%s</span>'
            '<span class="pt">%s</span>%s</h2>') % (hid, m2.group(1), m2.group(2), tag)
    if lead:
        head += '<p class="lead">%s</p>' % lead
    return head

body = re.sub(r'<h2 id="([^"]+)">(.*?)</h2>', part, body, flags=re.S)
body = body.replace("<blockquote>", '<blockquote class="sutra">')
body = body.replace("<table>", '<table class="t">')

# ---------- 封面 / 扉页 ----------
cover_html = kit.cover(
    title="起信",
    sub="《大乘起信论》通释",
    tag="一 卷 七 节",
    seal="信",
    gatha_first=("一心二门", "真如生灭"),
    gatha_second=("不觉还觉", "信入修行"),
    meta=["梁真谛译 · 唐实叉难陀译 会勘", "一心二门 · 三大熏习", "四信五门 · 三发心递升", "二〇二六年十二月"],
)
frontis_html = kit.frontis(
    title="起信",
    sub="《大乘起信论》通释",
    author="润泽",
    lines=[("底本", "梁·真谛译一卷 T1666、唐·实叉难陀译二卷 T1667，两译会勘并列"),
           ("体例", "一卷 · 义理分节 · 每节七段 · 历代诸说小栏"),
           ("参证", "楞伽藏识 · 楞严真心 · 坛经自性；雄东融西旁参"),
           ("版本", "v0.6.2 · 二〇二六年十二月")],
    seal="信",
)

FAVICON = ("<link rel=\"icon\" type=\"image/svg+xml\" href=\"data:image/svg+xml,"
           "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
           "%3Crect width='64' height='64' fill='%23994433'/%3E"
           "%3Ctext x='32' y='46' font-size='30' text-anchor='middle' "
           "fill='%23F7F4EE' font-family='serif'%3E%E4%BF%A1%3C/text%3E%3C/svg%3E\">")

CSS = """
:root{--paper:#F7F4EE;--paper2:#FCFAF6;--ink:#25211D;--ink2:#3B352F;--ochre:#994433;--brown:#7C6D5C;--line:#DCD5C8;}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);
  font-family:"Noto Serif SC","Songti SC","Source Han Serif SC",serif;
  -webkit-font-smoothing:antialiased;line-height:1.95;}
.page{max-width:780px;margin:0 auto;padding:56px 28px 80px;}

.toc{background:var(--paper2);border:1px solid var(--line);padding:22px 24px;margin-bottom:52px;}
.toc h4{margin:0 0 14px;font-size:13px;letter-spacing:.22em;color:var(--brown);font-weight:400;}
.toc ol{list-style:none;margin:0;padding:0;}
.toc li a{display:flex;gap:9px;align-items:baseline;text-decoration:none;color:var(--ink);
  font-size:14px;padding:5px 0;border-bottom:1px dotted #E4DDD0;}
.toc li a:hover{color:var(--ochre);}
.toc li.wide a{border-bottom:1px solid #E4DDD0;margin-top:6px;color:var(--brown);letter-spacing:.06em;}
.toc i{font-style:normal;font-size:11.5px;color:var(--ochre);min-width:20px;text-align:right;}

.toc .search{position:relative;margin:0 0 12px;}
.toc .search input{width:100%;padding:9px 12px;font-size:14.5px;color:var(--ink);
  background:var(--paper);border:1px solid var(--line);border-radius:6px;font-family:inherit;}
.toc .search input:focus{outline:none;border-color:var(--ochre);}
.sr{position:absolute;left:0;right:0;top:100%;margin-top:6px;background:var(--paper2);border:1px solid var(--line);
  border-radius:6px;box-shadow:0 6px 18px rgba(60,45,30,.14);max-height:320px;overflow:auto;z-index:30;}
.sr a{display:block;padding:8px 12px;text-decoration:none;color:var(--ink2);font-size:14px;border-bottom:1px dotted #EAE3D6;}
.sr a:hover{background:#F1EAE0;color:var(--ochre);}
.sr a .ss{display:block;font-size:12px;color:var(--brown);}
.sr .none{padding:10px 12px;font-size:13px;color:var(--brown);}

details.vol{border-top:1px solid #EAE3D6;}
details.vol:first-of-type{border-top:none;}
details.vol summary{cursor:pointer;list-style:none;display:flex;justify-content:flex-start;align-items:baseline;
  gap:8px;padding:11px 2px;font-size:15px;font-weight:600;letter-spacing:.12em;color:var(--ink);}
details.vol summary::before{content:"▾";color:var(--ochre);font-size:12px;}
details.vol:not([open]) summary::before{content:"▸";}
details.vol summary em{font-style:normal;font-size:12px;color:var(--brown);letter-spacing:.05em;margin-left:auto;}
details.vol ol{padding:2px 0 8px 26px;}
.toc li a{display:flex;gap:9px;align-items:baseline;text-align:left;}
.toc li a span{flex:1;}
.ltag{display:inline-block;margin:2px 0 0;font-size:12px;font-weight:400;letter-spacing:.14em;color:var(--ochre);background:#F1EAE0;border:1px solid var(--line);border-radius:2px;padding:2px 10px;}
.lead{margin:2px 0 24px;padding:12px 16px;background:#FBF3EE;border-left:2px solid var(--ochre);font-size:15.5px;color:var(--brown);line-height:1.85;}
.ldesc{margin:6px 2px 10px;font-size:12.5px;color:var(--brown);line-height:1.7;}
.line-nav{margin-top:20px;border-top:1px solid var(--line);padding-top:12px;}
.line-head{font-size:12px;letter-spacing:.22em;color:var(--brown);margin:0 0 10px;}
ol.wide-list{list-style:none;margin:10px 0 0;padding:0;border-top:1px solid #EAE3D6;}
ol.wide-list li.wide a{margin-top:0;}

#progress{position:fixed;top:0;left:0;height:2.5px;background:var(--ochre);width:0;z-index:50;}

h2{font-size:24px;font-weight:700;letter-spacing:.06em;margin:56px 0 24px;
  padding-top:20px;border-top:1px solid var(--line);}
h2::before{content:"";display:block;width:30px;height:2px;background:var(--ochre);margin:0 0 16px;}
h2.part{display:flex;flex-direction:column;gap:6px;padding-top:26px;margin-top:72px;}
h2.part::before{margin-bottom:14px;}
h2.part .pn{font-size:13px;font-weight:400;letter-spacing:.3em;color:var(--brown);}
h2.part .pt{font-size:27px;letter-spacing:.1em;}
h3{font-size:15px;font-weight:600;letter-spacing:.14em;color:var(--ochre);
  margin:30px 0 10px;display:flex;align-items:center;gap:10px;}
h3::after{content:"";flex:1;height:1px;background:#EAE3D6;}

p{margin:0 0 1.02em;font-size:17px;color:var(--ink2);text-align:justify;}
ul{margin:0 0 16px;padding-left:0;list-style:none;}
li{font-size:16.5px;color:var(--ink2);margin-bottom:8px;padding-left:16px;position:relative;text-align:justify;}
li::before{content:"";position:absolute;left:0;top:.85em;width:5px;height:5px;background:#C9B7A4;border-radius:50%;}
ol{margin:0 0 16px;padding-left:1.8em;}
ol li{padding-left:0;}
ol li::before{content:none;}

blockquote.sutra{margin:24px 0 28px;padding:18px 22px;background:#FBF3EE;
  border-left:3px solid var(--ochre);}
blockquote.sutra p{margin:0 0 .62em;font-size:16px;line-height:2.05;color:#4A4139;letter-spacing:.03em;}
blockquote.sutra p:last-child{margin-bottom:0;}
blockquote.sutra p strong{color:var(--ochre);font-weight:600;}

table.t{width:100%;border-collapse:collapse;margin:14px 0 26px;font-size:14px;}
table.t th,table.t td{border:1px solid var(--line);padding:9px 11px;text-align:left;
  vertical-align:top;line-height:1.72;word-break:break-word;}
table.t th{background:#F1EAE0;font-weight:600;color:var(--ink);}
table.t td{color:var(--ink2);}

.fig-todo{margin:10px 0;font-size:13.5px;color:var(--brown);letter-spacing:.08em;
  padding:18px;border:1px dashed var(--line);text-align:center;}
.foot{margin-top:68px;padding-top:24px;border-top:1px solid var(--line);text-align:center;
  font-size:13px;color:var(--brown);letter-spacing:.1em;line-height:2.1;}

@media (max-width:640px){
  .page{padding:30px 17px 54px;}
  h2.part .pt{font-size:22px;}
  h2{font-size:21px;margin-top:42px;}
  p{font-size:16px;}
  li{font-size:15.3px;}
  input{font-size:16px;}
  .toc li a{min-height:44px;align-items:center;padding:10px 0;}
  .line-head{font-size:13px;}
  .ldesc{font-size:13.5px;line-height:1.8;}
  table.t{font-size:13px;display:block;overflow-x:auto;white-space:nowrap;}
}
"""
CSS = CSS + kit.COVER_CSS + kit.FIG_CSS + """
figure.fig .fig-bg{width:100%;background-size:100% 100%;background-repeat:no-repeat;
  background-position:center;border:1px solid var(--line);background-color:var(--paper2);
  box-shadow:0 1px 4px rgba(60,45,30,.08);}
figure.fig svg{display:none;}
.cover .meta{line-height:2;}
.cover .meta span{display:inline-block;margin:2px 0;}
"""

HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
__FAVICON__
<title>润泽说 道可道之起信论 · 阅读版</title>
<style>__CSS__</style>
</head>
<body>
<div class="page">
  __COVER__
  __FRONTIS__
  <nav class="toc"><h4>目　录</h4><div class="search"><input id="q" type="text" autocomplete="off" placeholder="检索名相、人物、概念…"><div class="sr" id="sr" hidden></div></div>__NAV__</nav>
  <main>__BODY__</main>
  <div class="foot">润泽说 道可道之起信论 · 通释<br>一心开二门，真如与生灭；不觉还觉，信入修行</div>
</div>
<div id="progress"></div>
<script>__JS__</script>
</body>
</html>"""

JS = """
(function(){
var INDEX = __INDEX__;
var q = document.getElementById('q'), sr = document.getElementById('sr');
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function render(list){
  if(!list.length){sr.innerHTML='<div class="none">无相近条目</div>';sr.hidden=false;return;}
  sr.innerHTML=list.slice(0,40).map(function(x){return '<a href="'+x.href+'">'+esc(x.t)+'<span class="ss">'+esc(x.s)+'</span></a>';}).join('');
  sr.hidden=false;
}
q.addEventListener('input',function(){
  var v=q.value.trim().toLowerCase();
  if(!v){sr.hidden=true;sr.innerHTML='';return;}
  render(INDEX.filter(function(x){return x.t.toLowerCase().indexOf(v)>=0 || x.s.toLowerCase().indexOf(v)>=0;}));
});
document.addEventListener('click',function(e){if(!sr.contains(e.target)&&e.target!==q) sr.hidden=true;});
var bar=document.getElementById('progress');
function upd(){var h=document.documentElement;var p=h.scrollTop/(h.scrollHeight-h.clientHeight||1);bar.style.width=(p*100)+'%';}
window.addEventListener('scroll',upd,{passive:true});upd();
})();
"""
JS = JS.replace("__INDEX__", INDEX_JSON)

html_out = (HTML.replace("__CSS__", CSS).replace("__NAV__", nav)
            .replace("__BODY__", body).replace("__FAVICON__", FAVICON)
            .replace("__COVER__", cover_html).replace("__FRONTIS__", frontis_html)
            .replace("__JS__", JS))
OUT.write_text(html_out, encoding="utf-8")
print("ok", len(html_out), "chars |", len(sec_order), "节 |", len(_index), "词条索引 |", OUT)
