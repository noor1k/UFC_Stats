from __future__ import annotations

import streamlit as st
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import re
import html
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from typing import Optional
import pandas as pd
from bs4 import BeautifulSoup

try:
    import lxml  # noqa: F401
    BS_PARSER = "lxml"
except ImportError:
    BS_PARSER = "html.parser"

st.set_page_config(page_title="UFC_Stats", layout="centered")

st.markdown("""<style>
/* Убираем дефолтный header Streamlit, который перекрывает верх */
header[data-testid="stHeader"]{
    display:none !important;
}

/* Узкая вёрстка под телефон: 420px по центру */
.block-container{
    max-width:420px !important;
    padding-left:0.6rem !important;
    padding-right:0.6rem !important;
    padding-top:calc(0.8rem + env(safe-area-inset-top)) !important;
    margin:0 auto;
}

/* Заголовок: полностью влезает, по центру */
.app-title{
    text-align:center;
    margin:0 0 0.75rem 0;
    padding-top:0.2rem;
    font-size:clamp(1.3rem, 5.5vw, 1.8rem);
    line-height:1.3;
    letter-spacing:0.5px;
    overflow:visible;
    white-space:normal;
    word-break:keep-all;
    color:#000 !important;
    display:block;
}

/* Главная карточка: 3 колонки — боец 1 | центр | боец 2 */
.main-card{
    display:flex;
    flex-direction:row;
    align-items:flex-start;
    justify-content:space-between;
    gap:6px;
    padding:10px 4px;
    color:#000;
}
.main-card .fighter{
    flex:1 1 0;
    display:flex;
    flex-direction:column;
    align-items:center;
    text-align:center;
    gap:6px;
    min-width:0;
}
.main-card .fighter img{
    width:84px;
    height:84px;
    object-fit:cover;
    border-radius:50%;
    border:2px solid #2e3440;
    flex-shrink:0;
}
.main-card .fighter.winner img{
    border:3px solid #2ecc71;
    box-shadow:0 0 0 2px rgba(46,204,113,0.35);
}
.main-card .fighter .name{
    font-size:.85rem;
    font-weight:600;
    line-height:1.15;
    word-break:break-word;
    color:#000 !important;
}
.main-card .center{
    flex:0 0 30%;
    display:flex;
    flex-direction:column;
    align-items:center;
    justify-content:flex-start;
    text-align:center;
    padding-top:6px;
    color:#000;
}
.main-card .center .sim-label{
    font-size:.65rem;
    color:#000 !important;
    text-transform:uppercase;
    letter-spacing:1px;
    font-weight:600;
}
.main-card .center .sim-val{
    font-size:1.9rem;
    font-weight:800;
    line-height:1;
    margin:2px 0 4px 0;
}
.main-card .center .score-box{
    font-size:.7rem;
    color:#000 !important;
    text-transform:uppercase;
    letter-spacing:1px;
    margin-top:4px;
    font-weight:600;
}
.main-card .center .score-val{
    font-size:1.05rem;
    font-weight:800;
    line-height:1.1;
    margin-top:2px;
}
.main-card .center .score-val span{
    color:#000 !important;
}
/* Победитель по статистике — только цвет цифры, без обводки */
.main-card .center .score-val .winner-score{
    color:#2ecc71 !important;
    font-weight:800;
}

/* Кнопки — в столбик, по центру */
div[data-testid="stHorizontalBlock"]{
    flex-direction:column !important;
    gap:0.4rem !important;
    align-items:center !important;
}
div[data-testid="stHorizontalBlock"] > div[data-testid="column"]{
    width:100% !important;
    flex:1 1 100% !important;
}
div[data-testid="stHorizontalBlock"] button{
    display:block;
    margin:0 auto;
}

/* Таблицы-списки */
.stat-list{
    display:flex;
    flex-direction:column;
    gap:4px;
    width:100%;
    color:#000;
}
.stat-row{
    display:flex;
    align-items:center;
    justify-content:space-between;
    padding:6px 8px;
    border-radius:6px;
    background:rgba(136,136,136,0.08);
    font-size:.85rem;
    color:#000;
}
.stat-row .label{
    flex:1 1 40%;
    font-weight:600;
    color:#000 !important;
}
.stat-row .val{
    flex:0 0 22%;
    text-align:center;
    font-variant-numeric:tabular-nums;
    color:#000 !important;
}
.stat-row .diff{
    flex:0 0 18%;
    text-align:right;
    font-size:.75rem;
    color:#000 !important;
}
.stat-row .win{
    background-color: rgba(46,204,113,0.22);
    color:#000 !important;
    font-weight:bold;
    border:2px solid #2ecc71;
    border-radius:6px;
}

/* Категории */
.cat-row{
    display:flex;
    align-items:center;
    justify-content:space-between;
    padding:6px 8px;
    border-radius:6px;
    background:rgba(136,136,136,0.08);
    font-size:.85rem;
    color:#000;
}
.cat-row .label{
    flex:1 1 50%;
    font-weight:600;
    color:#000 !important;
    font-size:.8rem;
}
.cat-row .val{
    flex:0 0 18%;
    text-align:center;
    font-variant-numeric:tabular-nums;
    color:#000 !important;
}
.cat-row .diff{
    flex:0 0 14%;
    text-align:right;
    font-size:.75rem;
    color:#000 !important;
}
.cat-row .green{
    background-color: rgba(46,204,113,0.25);
    color:#000 !important;
    font-weight:bold;
    border-radius:6px;
}
.cat-row .red{
    background-color: rgba(255,75,75,0.25);
    color:#000 !important;
    font-weight:bold;
    border-radius:6px;
}

h3{ color:#000 !important; }

div[data-testid="stVerticalBlock"]{ gap:0.5rem !important; }
div[data-testid="stContainer"]{ padding:0.5rem !important; }
</style>""", unsafe_allow_html=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9,fr;q=0.8"
}

DNA_CATEGORIES = {
    "Ударная техника (Striking)": [
        "Striking Output", "Striking Volume", "Striking Efficiency",
        "Striking Threat", "Kickboxing", "Clinch Striking", "Defensive Striking"
    ],
    "Борьба и партер (Grappling)": [
        "Wrestling", "Pressure Wrestling", "Top Control",
        "Submission", "Anti-Wrestling", "Grappling Defense", "Scrambler"
    ],
    "Урон и финиши (Damage & Finishing)": [
        "Power", "Finisher", "Damage Resistance"
    ],
    "Динамика и темп (Fight Dynamics)": [
        "Fast Starter", "Pace", "Late-Round Riser"
    ],
    "Универсальность (Global)": [
        "Versatility"
    ]
}

CORE_SIMILARITY_CATEGORIES = [
    "Ударная техника (Striking)",
    "Борьба и партер (Grappling)",
    "Урон и финиши (Damage & Finishing)",
    "Динамика и темп (Fight Dynamics)"
]

ROUND_SPECS = {
    "reach": 1,
    "sd": 2,
    "sdef": 0,
    "td": 2,
    "tdef": 0,
    "ctrl": 0,
}


def _build_session(headers: dict) -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=0.8,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",)
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=10)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(headers)
    return session


@st.cache_resource
def get_fi_session() -> requests.Session:
    return _build_session(HEADERS)


def _is_valid_fighter_url(url: str) -> bool:
    if not url:
        return False
    parsed = urllib.parse.urlparse(url.strip())
    host = parsed.netloc.lower()
    return (
        parsed.scheme in ("http", "https")
        and (host == "fightintelligence.net" or host.endswith(".fightintelligence.net"))
        and "/fighters/" in parsed.path
    )


def _render_avatar_html(img_url: Optional[str], name: str) -> str:
    if not img_url or not img_url.startswith(("http://", "https://")):
        return ""
    safe_src = html.escape(img_url, quote=True)
    safe_alt = html.escape(name, quote=True)
    return f'<img src="{safe_src}" alt="{safe_alt}">'


def _render_main_card(
    safe_n1: str, i1: Optional[str],
    safe_n2: str, i2: Optional[str],
    sim: float,
    score1: int, score2: int
) -> None:
    sim_color = "#2ecc71" if sim > 50 else "#ff4b4b"

    f1_win = score1 > score2
    f2_win = score2 > score1

    c1_cls = "winner" if f1_win else ""
    c2_cls = "winner" if f2_win else ""

    sc1_cls = "winner-score" if f1_win else ""
    sc2_cls = "winner-score" if f2_win else ""

    with st.container(border=True):
        st.markdown(
            f'<div class="main-card">'
            f'  <div class="fighter {c1_cls}">'
            f'    {_render_avatar_html(i1, safe_n1)}'
            f'    <div class="name">{safe_n1}</div>'
            f'  </div>'
            f'  <div class="center">'
            f'    <div class="sim-label">Схожесть</div>'
            f'    <div class="sim-val" style="color:{sim_color};">{sim:.0f}%</div>'
            f'    <div class="score-box">Статистика</div>'
            f'    <div class="score-val">'
            f'      <span class="{sc1_cls}">{score1}</span>'
            f'      <span style="color:#000;margin:0 4px;">:</span>'
            f'      <span class="{sc2_cls}">{score2}</span>'
            f'    </div>'
            f'  </div>'
            f'  <div class="fighter {c2_cls}">'
            f'    {_render_avatar_html(i2, safe_n2)}'
            f'    <div class="name">{safe_n2}</div>'
            f'  </div>'
            f'</div>',
            unsafe_allow_html=True
        )


def _find_metric_val(dna_dict: dict, metric_name: str):
    if metric_name in dna_dict:
        return dna_dict[metric_name]
    norm_target = re.sub(r"[^a-z]", "", metric_name.lower())
    for k, v in dna_dict.items():
        if re.sub(r"[^a-z]", "", k.lower()) == norm_target:
            return v
    return None


def calc_category_breakdown(d1: dict, d2: dict) -> list[dict]:
    cat_rows = []
    for cat_name, metrics in DNA_CATEGORIES.items():
        vals1, vals2 = [], []
        for m in metrics:
            v1 = _find_metric_val(d1, m)
            v2 = _find_metric_val(d2, m)
            if v1 is not None and v2 is not None:
                vals1.append(v1)
                vals2.append(v2)
        if not vals1:
            continue
        raw_avg1 = sum(vals1) / len(vals1)
        raw_avg2 = sum(vals2) / len(vals2)
        avg1 = round(raw_avg1, 1)
        avg2 = round(raw_avg2, 1)
        diff_cat = round(raw_avg1 - raw_avg2, 1)
        total_m = len(metrics)
        matched_m = len(vals1)
        cat_label = cat_name if matched_m == total_m else f"{cat_name} [{matched_m}/{total_m}]"
        cat_rows.append({
            "Категория": cat_label,
            "Боец 1": avg1,
            "Боец 2": avg2,
            "Разница": diff_cat
        })
    return cat_rows


def calc_dna_similarity(d1: dict, d2: dict) -> float:
    cat_sims = []
    for cat_name in CORE_SIMILARITY_CATEGORIES:
        metrics = DNA_CATEGORIES[cat_name]
        vals1, vals2 = [], []
        for m in metrics:
            v1 = _find_metric_val(d1, m)
            v2 = _find_metric_val(d2, m)
            if v1 is not None and v2 is not None:
                vals1.append(v1)
                vals2.append(v2)
        if not vals1:
            continue
        avg1 = sum(vals1) / len(vals1)
        avg2 = sum(vals2) / len(vals2)
        diff = abs(avg1 - avg2)
        cat_sim = max(0.0, min(100.0, 100.0 - diff * 2.2))
        cat_sims.append(cat_sim)

    if not cat_sims:
        return 0.0

    return round(sum(cat_sims) / len(cat_sims), 1)


def _extract_dna_metrics(txt: str) -> dict[str, int]:
    dna_part = (
        txt.split("All 21 dimensions", 1)[1].split("Percentiles vs", 1)[0]
        if "All 21 dimensions" in txt
        else txt
    )

    all_expected = [m for metrics in DNA_CATEGORIES.values() for m in metrics]
    norm_to_canon = {re.sub(r"[^a-z]", "", m.lower()): m for m in all_expected}

    dna: dict[str, int] = {}

    for k, v in re.findall(r"([A-Za-z][A-Za-z\s\-]*?)\s+P(\d+)", dna_part):
        norm = re.sub(r"[^a-z]", "", k.lower())
        canon = norm_to_canon.get(norm)
        if canon and canon not in dna:
            dna[canon] = int(v)

    for metric in all_expected:
        if metric in dna:
            continue
        m_rev = re.search(
            rf"P(\d{{1,3}})\s+(?:[A-Za-z\s\-]*?)?\b{re.escape(metric)}\b", txt, re.I
        )
        if m_rev:
            dna[metric] = int(m_rev.group(1))
            continue
        m_fwd = re.search(rf"\b{re.escape(metric)}\b\s+P(\d{{1,3}})", txt, re.I)
        if m_fwd:
            dna[metric] = int(m_fwd.group(1))

    return dna


def _clean_zero(v):
    return None if v == 0 else v


def _extract_fi_stats(txt: str) -> dict:
    def grab(pattern: str, default=None):
        m = re.search(pattern, txt, re.I)
        return float(m.group(1)) if m else default

    landed = grab(r"(\d+\.\d+)\s+Landed\s*/\s*min")
    absorbed = grab(r"(\d+\.\d+)\s+Absorbed\s*/\s*min")
    sd = round(landed - absorbed, 2) if (landed is not None and absorbed is not None) else None

    cm = re.search(r"(\d+):(\d+)\s+Control\s*/\s*15\s*min", txt, re.I)

    reach = grab(r"(\d+(?:\.\d+)?)\s*cm\s+Reach", None)
    if reach is None:
        reach = grab(r"Reach\s+(\d+(?:\.\d+)?)\s*cm", None)

    sdef = grab(r"(\d+(?:\.\d+)?)%\s+Defense", None)
    if sdef is None:
        sdef = grab(r"Defense\s+(\d+(?:\.\d+)?)%", None)

    tdef = grab(r"(\d+(?:\.\d+)?)%\s+TD\s+defense", None)
    if tdef is None:
        tdef = grab(r"TD\s+defense\s+(\d+(?:\.\d+)?)%", None)

    return {
        "reach": _clean_zero(reach),
        "sd": sd,
        "sdef": sdef,
        "td": grab(r"(\d+\.\d+)\s+TD\s*/\s*15\s*min", None),
        "tdef": tdef,
        "ctrl": (int(cm.group(1)) * 60 + int(cm.group(2))) if cm else None
    }


def fmt_t(s: float) -> str:
    if s < 0:
        return f"-{fmt_t(-s)}"
    sec = int(round(s))
    return f"{sec // 60}:{sec % 60:02d}"


@st.cache_data(ttl=3600, show_spinner=False)
def load_fighter(url: str) -> dict:
    session = get_fi_session()
    try:
        resp = session.get(url, timeout=12)
        resp.raise_for_status()
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        raise ValueError(f"Сервер вернул ошибку HTTP {status} для {url}") from exc
    except requests.RequestException as exc:
        raise ValueError(f"Не удалось подключиться к {url}: {exc}") from exc

    sp = BeautifulSoup(resp.text, BS_PARSER)

    h1 = sp.find("h1")
    if not h1:
        raise ValueError(
            f"Не удалось найти профиль бойца на странице (возможно, сработала защита или неверная ссылка): {url}"
        )

    raw_name = h1.get_text(" ", strip=True).split("#")[0].strip()
    name = re.sub(r'\s*["«“].*?["»”]\s*', " ", raw_name).strip()

    img = next(
        (
            s if s.startswith("http") else f"https://fightintelligence.net{s}"
            for i in sp.find_all("img")
            if "/images/fighters/" in (s := i.get("src", ""))
        ),
        None
    )

    for hidden in sp.select("[hidden], [style*='display:none'], [style*='display: none']"):
        hidden.decompose()

    txt = sp.get_text(" ", strip=True)
    dna = _extract_dna_metrics(txt)
    stats = _extract_fi_stats(txt)

    return {
        "name": name,
        "img": img,
        "dna": dna,
        "stats": stats,
    }


def preload_fi(u1: str, u2: str):
    with ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(load_fighter, u1)
        f2 = ex.submit(load_fighter, u2)
        errs = []
        r1 = r2 = None
        try:
            r1 = f1.result()
        except Exception as e:
            errs.append(f"Боец 1: {e}")
        try:
            r2 = f2.result()
        except Exception as e:
            errs.append(f"Боец 2: {e}")
        if errs:
            raise ValueError("; ".join(errs))
        return r1, r2


def _render_cat_list(cat_rows: list[dict]) -> None:
    parts = ['<div class="stat-list">']
    for row in cat_rows:
        cat = html.escape(str(row["Категория"]))
        v1 = row["Боец 1"]
        v2 = row["Боец 2"]
        diff = row["Разница"]
        c1 = "green" if diff >= 22 else ("red" if diff <= -22 else "")
        c2 = "green" if diff <= -22 else ("red" if diff >= 22 else "")
        parts.append(
            f'<div class="cat-row">'
            f'<div class="label">{cat}</div>'
            f'<div class="val {c1}">{v1:.1f}</div>'
            f'<div class="val {c2}">{v2:.1f}</div>'
            f'<div class="diff">{diff:+.1f}</div>'
            f'</div>'
        )
    parts.append('</div>')
    st.markdown("".join(parts), unsafe_allow_html=True)


def _render_stat_list(rows: list[tuple], cmp_pairs: list[tuple]) -> None:
    parts = ['<div class="stat-list">']
    for i, (label, v1s, v2s, diffs) in enumerate(rows):
        val1, val2 = cmp_pairs[i]
        c1 = "win" if (val1 is not None and val2 is not None and val1 > val2) else ""
        c2 = "win" if (val1 is not None and val2 is not None and val2 > val1) else ""
        parts.append(
            f'<div class="stat-row">'
            f'<div class="label">{html.escape(label)}</div>'
            f'<div class="val {c1}">{html.escape(v1s)}</div>'
            f'<div class="val {c2}">{html.escape(v2s)}</div>'
            f'<div class="diff">{html.escape(diffs)}</div>'
            f'</div>'
        )
    parts.append('</div>')
    st.markdown("".join(parts), unsafe_allow_html=True)


qp = st.query_params
st.markdown('<h1 class="app-title">UFC_Stats</h1>', unsafe_allow_html=True)
u1 = st.text_input("Боец 1", value=qp.get("u1", ""), placeholder="https://fightintelligence.net/fighters/...")
u2 = st.text_input("Боец 2", value=qp.get("u2", ""), placeholder="https://fightintelligence.net/fighters/...")

bc, br = st.columns(2)
if bc.button("Сравнить", type="primary", use_container_width=True):
    u1_clean, u2_clean = u1.strip(), u2.strip()
    if _is_valid_fighter_url(u1_clean) and _is_valid_fighter_url(u2_clean):
        st.query_params.update({"u1": u1_clean, "u2": u2_clean, "run": "1"})
    else:
        st.query_params.update({"u1": u1_clean, "u2": u2_clean, "run": "0"})
        st.warning("Вставьте две полные корректные ссылки с fightintelligence.net (содержащие /fighters/)")
        st.rerun()

if br.button("Обновить", help="Сбросить кэш и скачать свежие данные с сайта", use_container_width=True):
    u1c_now = qp.get("u1", "").strip()
    u2c_now = qp.get("u2", "").strip()
    if u1c_now:
        load_fighter.clear(u1c_now)
    if u2c_now:
        load_fighter.clear(u2c_now)
    if not u1c_now and not u2c_now:
        load_fighter.clear()
    st.rerun()

if qp.get("run") == "1" and _is_valid_fighter_url(qp.get("u1", "")) and _is_valid_fighter_url(qp.get("u2", "")):
    u1c, u2c = qp["u1"].strip(), qp["u2"].strip()
    try:
        with st.spinner("Загружаем профили с FIGHTintelligence..."):
            b1, b2 = preload_fi(u1c, u2c)
    except Exception as e:
        st.error(f"Ошибка при загрузке данных бойцов: {e}")
        st.stop()

    n1, i1, d1, st1 = b1["name"], b1["img"], b1["dna"], b1["stats"]
    n2, i2, d2, st2 = b2["name"], b2["img"], b2["dna"], b2["stats"]

    col_n1 = n1
    col_n2 = f"{n2} (2)" if n2 == n1 else n2
    if col_n2 == col_n1:
        col_n2 = f"{col_n2} (2)"

    safe_n1 = html.escape(n1)
    safe_n2 = html.escape(f"{n2} (2)" if n2 == n1 else n2)

    sim = calc_dna_similarity(d1, d2)

    stat_keys = ["reach", "sd", "sdef", "td", "tdef", "ctrl"]
    v1 = [st1.get(k) for k in stat_keys]
    v2 = [st2.get(k) for k in stat_keys]

    cmp_pairs = []
    score1, score2 = 0, 0
    for key, x, y in zip(stat_keys, v1, v2):
        digits = ROUND_SPECS[key]
        rx = round(float(x), digits) if x is not None else None
        ry = round(float(y), digits) if y is not None else None
        cmp_pairs.append((rx, ry))
        if rx is not None and ry is not None:
            if rx > ry:
                score1 += 1
            elif ry > rx:
                score2 += 1

    if len(d1) < 21 or len(d2) < 21:
        st.warning(
            f"Часть параметров Style DNA не найдена на странице "
            f"({safe_n1}: {len(d1)}/21, {safe_n2}: {len(d2)}/21)."
        )

    _render_main_card(
        safe_n1, i1, safe_n2, i2,
        sim, score1, score2
    )

    if d1 and d2:
        cat_rows = calc_category_breakdown(d1, d2)
        if cat_rows:
            st.subheader("📊 Категории")
            _render_cat_list(cat_rows)

        def calc_diff_str(x, y, u, tm=False, decimals=2):
            if x is None or y is None:
                return "—"
            d = abs(x - y)
            if d == 0:
                return f"0 {u}"
            if tm:
                ds = fmt_t(d)
            elif decimals == 0:
                ds = f"{int(round(d))}"
            elif float(d).is_integer() and decimals >= 1:
                ds = f"{int(d)}"
            else:
                ds = f"{d:.{decimals}f}"
            return f"+{ds} {u}"

        def fmt_val(val, template, tm=False):
            if val is None:
                return "—"
            return fmt_t(val) if tm else template.format(val)

        rows = [
            ("Reach",
             fmt_val(cmp_pairs[0][0], "{:.1f} см"),
             fmt_val(cmp_pairs[0][1], "{:.1f} см"),
             calc_diff_str(cmp_pairs[0][0], cmp_pairs[0][1], "см", decimals=1)),
            ("SD",
             fmt_val(cmp_pairs[1][0], "{:+.2f}"),
             fmt_val(cmp_pairs[1][1], "{:+.2f}"),
             calc_diff_str(cmp_pairs[1][0], cmp_pairs[1][1], "уд/мин", decimals=2)),
            ("Sdef",
             fmt_val(cmp_pairs[2][0], "{:.0f}%"),
             fmt_val(cmp_pairs[2][1], "{:.0f}%"),
             calc_diff_str(cmp_pairs[2][0], cmp_pairs[2][1], "%", decimals=0)),
            ("TD",
             fmt_val(cmp_pairs[3][0], "{:.2f}"),
             fmt_val(cmp_pairs[3][1], "{:.2f}"),
             calc_diff_str(cmp_pairs[3][0], cmp_pairs[3][1], "TD", decimals=2)),
            ("Tdef",
             fmt_val(cmp_pairs[4][0], "{:.0f}%"),
             fmt_val(cmp_pairs[4][1], "{:.0f}%"),
             calc_diff_str(cmp_pairs[4][0], cmp_pairs[4][1], "%", decimals=0)),
            ("Ctrl",
             fmt_val(cmp_pairs[5][0], "", tm=True),
             fmt_val(cmp_pairs[5][1], "", tm=True),
             calc_diff_str(cmp_pairs[5][0], cmp_pairs[5][1], "мин", tm=True))
        ]
        st.subheader("📈 Статистика")
        _render_stat_list(rows, cmp_pairs)

    else:
        st.info("Данные Style DNA для одного или обоих бойцов отсутствуют на странице.")