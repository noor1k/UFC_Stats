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

st.set_page_config(page_title="Cage Money", layout="wide")

st.markdown("""<style>
.block-container{
    max-width:960px;
    padding-top:1.5rem;
    margin:0 auto;
}
h1{
    text-align:center;
    margin-bottom:1.2rem;
    font-size:clamp(1.4rem,5vw,2.2rem);
}

.card{
    display:flex;
    flex-direction:column;
    align-items:center;
    justify-content:center;
    text-align:center;
    min-height:215px;
    padding:14px 8px;
}
.card img{
    width:130px;
    height:130px;
    object-fit:cover;
    border-radius:50%;
    border:3px solid #2e3440;
    margin-bottom:10px;
}
.card h3{
    margin:0 0 8px;
    font-size:1.3rem;
    word-break:break-word;
    line-height:1.2;
}

.sim{
    display:flex;
    flex-direction:column;
    align-items:center;
    justify-content:center;
    min-height:215px;
    text-align:center;
}
.sim span{
    font-size:.9rem;
    color:#888;
    text-transform:uppercase;
    letter-spacing:1px;
}
.stat-score-box{
    margin-top:14px;
    padding-top:10px;
    border-top:1px solid rgba(136,136,136,0.25);
    width:100%;
}
.stat-score-val{
    font-size:1.75rem;
    font-weight:800;
    margin:2px 0 0;
    line-height:1.1;
}

/* --- Мобильный вертикальный вид (iPhone XR: 414x896) --- */
@media (max-width: 480px){
    .block-container{
        padding-left:0.5rem !important;
        padding-right:0.5rem !important;
        padding-top:0.75rem !important;
    }
    h1{
        font-size:1.45rem;
        margin-bottom:0.75rem;
    }

    /* Карточки: вертикальная раскладка */
    .card{
        min-height:0;
        padding:8px 4px;
        flex-direction:row;
        justify-content:flex-start;
        text-align:left;
        gap:10px;
    }
    .card img{
        width:56px;
        height:56px;
        border-width:2px;
        margin-bottom:0;
        flex-shrink:0;
    }
    .card h3{
        font-size:1rem;
        margin:0;
        line-height:1.15;
    }

    .sim{
        min-height:0;
        padding:6px 0;
        flex-direction:row;
        justify-content:center;
        gap:8px;
        flex-wrap:wrap;
    }
    .sim > span{
        display:none;
    }
    .sim > div[style*="font-size:2.6rem"]{
        font-size:1.6rem !important;
        margin:0 !important;
        line-height:1 !important;
    }
    .stat-score-box{
        margin-top:0;
        padding-top:0;
        border-top:none;
        width:auto;
        display:flex;
        flex-direction:row;
        align-items:center;
        gap:6px;
    }
    .stat-score-box > span{
        font-size:.7rem;
    }
    .stat-score-val{
        font-size:1rem !important;
        margin:0 !important;
    }
    .stat-score-val span{
        font-size:1rem !important;
    }

    /* Кнопки: в одну колонку */
    div[data-testid="stHorizontalBlock"]{
        flex-direction:column !important;
        gap:0.4rem !important;
    }
    div[data-testid="stHorizontalBlock"] > div[data-testid="column"]{
        width:100% !important;
        flex:1 1 100% !important;
    }

    /* Таблицы: горизонтальный скролл */
    div[data-testid="stDataFrame"]{
        overflow-x:auto !important;
        -webkit-overflow-scrolling:touch;
    }
    div[data-testid="stDataFrame"] table{
        min-width:520px;
    }

    div[data-testid="stVerticalBlock"]{
        gap:0.5rem !important;
    }
    div[data-testid="stContainer"]{
        padding:0.5rem !important;
    }
}

@media (max-width: 360px){
    .card img{
        width:44px;
        height:44px;
    }
    .card h3{
        font-size:.9rem;
    }
    .sim > div[style*="font-size:2.6rem"]{
        font-size:1.4rem !important;
    }
}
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

GREEN = "background-color: rgba(46, 204, 113, 0.25); color: #2ecc71; font-weight: bold;"
RED = "background-color: rgba(255, 75, 75, 0.25); color: #ff6b6b; font-weight: bold;"

WIN_CELL = (
    "background-color: rgba(46, 204, 113, 0.22); "
    "color: #2ecc71; "
    "font-weight: bold; "
    "border: 2px solid #2ecc71; "
    "border-radius: 6px;"
)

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


def _render_fighters_header(
    safe_n1: str, i1: Optional[str],
    safe_n2: str, i2: Optional[str],
    mid_html: str
) -> None:
    with st.container(border=True):
        a, mid, b = st.columns([1.3, 1.0, 1.3])
        for col, safe_nm, im in [(a, safe_n1, i1), (b, safe_n2, i2)]:
            col.markdown(
                f'<div class="card">'
                f'{_render_avatar_html(im, safe_nm)}'
                f'<h3>{safe_nm}</h3>'
                f'</div>',
                unsafe_allow_html=True
            )
        mid.markdown(mid_html, unsafe_allow_html=True)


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


qp = st.query_params
st.title("Cage Money — Style DNA")
c1, c2 = st.columns(2, gap="medium")
u1 = c1.text_input("Боец 1", value=qp.get("u1", ""), placeholder="https://fightintelligence.net/fighters/...")
u2 = c2.text_input("Боец 2", value=qp.get("u2", ""), placeholder="https://fightintelligence.net/fighters/...")

_, bc, br, _ = st.columns([1.45, 1.15, 0.95, 1.45])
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
    sim_color = "#2ecc71" if sim >= 60 else "#ff4b4b"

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

    c_s1 = "#2ecc71" if score1 > score2 else ("#ff4b4b" if score1 < score2 else "#f0f2f6")
    c_s2 = "#2ecc71" if score2 > score1 else ("#ff4b4b" if score2 < score1 else "#f0f2f6")

    if len(d1) < 21 or len(d2) < 21:
        st.warning(
            f"Часть параметров Style DNA не найдена на странице "
            f"({safe_n1}: {len(d1)}/21, {safe_n2}: {len(d2)}/21)."
        )

    sim_mid_html = (
        f'<div class="sim">'
        f'<span>Схожесть</span>'
        f'<div style="font-size:2.6rem;font-weight:800;color:{sim_color};margin:4px 0 0;line-height:1.1;">{sim:.0f}%</div>'
        f'<div class="stat-score-box">'
        f'<span>Статистика</span>'
        f'<div class="stat-score-val">'
        f'<span style="color:{c_s1};font-size:1.75rem;">{score1}</span>'
        f'<span style="color:#888;font-size:1.4rem;margin:0 6px;">:</span>'
        f'<span style="color:{c_s2};font-size:1.75rem;">{score2}</span>'
        f'</div>'
        f'</div>'
        f'</div>'
    )
    _render_fighters_header(safe_n1, i1, safe_n2, i2, sim_mid_html)

    if d1 and d2:
        cat_rows = calc_category_breakdown(d1, d2)
        if cat_rows:
            st.subheader("📊 Разница по основным категориям")
            col_b1 = f"{col_n1} (ср. P)"
            col_b2 = f"{col_n2} (ср. P)"
            cat_df = pd.DataFrame(cat_rows).rename(columns={
                "Боец 1": col_b1,
                "Боец 2": col_b2
            })

            def highlight_row_sides(row):
                styles = pd.Series("", index=row.index)
                diff_val = row["Разница"]
                if diff_val >= 22.0:
                    styles[col_b1] = GREEN
                    styles[col_b2] = RED
                elif diff_val <= -22.0:
                    styles[col_b1] = RED
                    styles[col_b2] = GREEN
                return styles

            st.dataframe(
                cat_df.style
                .apply(highlight_row_sides, axis=1)
                .format({col_b1: "{:.1f}", col_b2: "{:.1f}", "Разница": "{:+.1f}"}),
                use_container_width=True,
                hide_index=True
            )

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
            ("Размах рук (Reach)",
             fmt_val(cmp_pairs[0][0], "{:.1f} см"),
             fmt_val(cmp_pairs[0][1], "{:.1f} см"),
             calc_diff_str(cmp_pairs[0][0], cmp_pairs[0][1], "см", decimals=1)),
            ("Sig. Strikes Differential",
             fmt_val(cmp_pairs[1][0], "{:+.2f} /мин"),
             fmt_val(cmp_pairs[1][1], "{:+.2f} /мин"),
             calc_diff_str(cmp_pairs[1][0], cmp_pairs[1][1], "уд/мин", decimals=2)),
            ("Striking Defense",
             fmt_val(cmp_pairs[2][0], "{:.0f}%"),
             fmt_val(cmp_pairs[2][1], "{:.0f}%"),
             calc_diff_str(cmp_pairs[2][0], cmp_pairs[2][1], "%", decimals=0)),
            ("Takedown Average (/15m)",
             fmt_val(cmp_pairs[3][0], "{:.2f}"),
             fmt_val(cmp_pairs[3][1], "{:.2f}"),
             calc_diff_str(cmp_pairs[3][0], cmp_pairs[3][1], "TD", decimals=2)),
            ("Takedown Defense",
             fmt_val(cmp_pairs[4][0], "{:.0f}%"),
             fmt_val(cmp_pairs[4][1], "{:.0f}%"),
             calc_diff_str(cmp_pairs[4][0], cmp_pairs[4][1], "%", decimals=0)),
            ("Control Time (/15m)",
             fmt_val(cmp_pairs[5][0], "", tm=True),
             fmt_val(cmp_pairs[5][1], "", tm=True),
             calc_diff_str(cmp_pairs[5][0], cmp_pairs[5][1], "мин", tm=True))
        ]
        rdf = pd.DataFrame(rows, columns=["Показатель", col_n1, col_n2, "Разница"])

        label_to_pair = {rows[i][0]: cmp_pairs[i] for i in range(len(rows))}

        def hl_stats(r):
            s = pd.Series("", index=r.index)
            pair = label_to_pair.get(r["Показатель"])
            if not pair:
                return s
            val1, val2 = pair
            if val1 is not None and val2 is not None:
                if val1 > val2:
                    s[col_n1] = WIN_CELL
                elif val2 > val1:
                    s[col_n2] = WIN_CELL
            return s

        st.subheader("📈 Статистика")
        st.dataframe(rdf.style.apply(hl_stats, axis=1), use_container_width=True, hide_index=True)

    else:
        st.info("Данные Style DNA для одного или обоих бойцов отсутствуют на странице.")