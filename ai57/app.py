"""News Headline Categorizer & Daily Brief  (Streamlit + Pandas + optional Groq AI)."""
import json
import os
import re
import time
import datetime as dt
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

try:  # load GROQ_API_KEY from a local .env file if present
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

st.set_page_config(page_title="News Headline Categorizer & Daily Brief", page_icon="📰", layout="wide")

DATA = Path(__file__).parent / "data" / "headlines.csv"
MODEL = "llama-3.3-70b-versatile"

CATS = {
    "Politics": ("🏛️", "#12284c", r"parliament|election|minister|senate|government|policy|vote|lawmaker|bill\b|president|coalition|council|cabinet"),
    "Business & Economy": ("📈", "#1d6fb8", r"market|inflation|econom|stock|bank|trade|compan|earnings|jobs|interest rate|retail|startup|prices|wages|manufactur"),
    "Technology": ("💻", "#5b4bd6", r"\bai\b|software|chip|\bapp\b|semiconductor|robot|cloud|smartphone|tech|platform|device|algorithm|broadband"),
    "Sports": ("🏆", "#d9822b", r"match|league|tournament|\bcup\b|coach|championship|\bteam|season|player|athlete|marathon|stadium"),
    "Health": ("❤️", "#d6455d", r"health|hospital|vaccine|patient|clinical|disease|wellness|medical|nutrition|doctor|clinic"),
    "Education": ("🎓", "#2a9d8f", r"school|student|universit|teacher|curriculum|exam|campus|scholarship|education|literacy|classroom"),
    "Entertainment": ("🎬", "#c2410c", r"film|festival|album|series|box office|concert|streaming|actor|theatre|music|premiere"),
    "Science & Environment": ("🌿", "#3f8f4f", r"climate|species|research|space|telescope|emission|scientist|ocean|renewable|wildlife|satellite|forest|solar"),
    "World News": ("🌍", "#4a6fa5", r"summit|international|united nations|border|refugee|global|treaty|\baid\b|nations|diplomat|overseas"),
    "Crime & Safety": ("🛡️", "#7a2e3a", r"police|arrest|fraud|theft|court|investigat|safety|robbery|scam|fire\b|accident|cyber|suspect"),
}
RX = {k: re.compile(r"\b(?:" + v[2] + ")", re.I) for k, v in CATS.items()}
PAGES = ["Dashboard", "All Headlines", *CATS.keys(), "Daily Brief"]
ICON = {"Dashboard": "🏠", "All Headlines": "📰", "Daily Brief": "📝", **{k: v[0] for k, v in CATS.items()}}

POOL = [
    ("City council approves plan for new public library branch", "Construction is expected to begin next year, according to the council's published agenda.", "Civic Ledger"),
    ("Study links regular exercise to improved sleep quality in adults", "Researchers followed participants over six months and reported modest but consistent improvements.", "Northline Times"),
    ("Tech company releases update to improve smartphone battery management", "The update adds adaptive charging settings and fixes several reported bugs.", "Atlas Report"),
    ("Exporters report steady demand as trade volumes stabilize", "Port data shows container traffic was roughly unchanged from the previous month.", "Meridian Wire"),
]

st.markdown("""
<style>
.block-container{padding-top:1.4rem;max-width:1350px}
[data-testid=stSidebar]{background:#12284c}
[data-testid=stSidebar] *{color:#dbe5f7!important}
[data-testid=stSidebar] input{color:#0f1b33!important}
div[data-testid=stVerticalBlockBorderWrapper]{border-radius:16px;box-shadow:0 1px 3px rgba(15,27,51,.07),0 4px 14px rgba(15,27,51,.05);background:#fff}
.tag{display:inline-block;font-size:11px;font-weight:700;padding:2px 10px;border-radius:20px;color:#fff}
.hl{font-weight:600;font-size:15px;line-height:1.35;margin:6px 0 4px}
.sub{color:#64708a;font-size:13px}
h1,h2,h3{color:#12284c}
</style>""", unsafe_allow_html=True)


# ---------- categorization ----------
def classify_keyword(text: str) -> str:
    scores = {k: len(rx.findall(text)) for k, rx in RX.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "World News"


def get_client():
    key = os.getenv("GROQ_API_KEY", "")
    try:
        key = key or st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        pass
    key = key or st.session_state.get("manual_key", "")
    if not key or key.lower().startswith("your"):
        return None
    try:
        from groq import Groq
        return Groq(api_key=key)
    except Exception:
        return None


def ai_categorize(client, texts):
    """Ask Groq to label headlines; returns list or None on any problem."""
    prompt = ("Classify each news headline into exactly one of these categories: "
              + ", ".join(CATS) + ". Reply ONLY with a JSON array of category names, same order.\n"
              + json.dumps(texts))
    try:
        r = client.chat.completions.create(model=MODEL, temperature=0, messages=[{"role": "user", "content": prompt}])
        out = json.loads(re.search(r"\[.*\]", r.choices[0].message.content, re.S).group(0))
        if len(out) == len(texts) and all(o in CATS for o in out):
            return out
    except Exception:
        pass
    return None


def categorize(texts):
    client = get_client() if st.session_state.get("use_ai") else None
    if client:
        out = ai_categorize(client, texts)
        if out:
            return out
        st.warning("AI categorization was unavailable, so keyword rules were used.")
    return [classify_keyword(t) for t in texts]


# ---------- brief ----------
def build_brief(df):
    if df.empty:
        raise ValueError("No headlines available to summarize.")
    picks, used = [], set()
    for r in df.sort_values(["important", "published"], ascending=False).itertuples():
        if r.category not in used and len(picks) < 5:
            used.add(r.category)
            picks.append(r)
    fallback = [f"{r.category}: {r.headline.rstrip('.')}. {r.description.split('. ')[0].rstrip('.')}." for r in picks]
    client = get_client() if st.session_state.get("use_ai") else None
    if client:
        facts = "\n".join(f"- [{r.category}] {r.headline}. {r.description}" for r in picks)
        try:
            res = client.chat.completions.create(model=MODEL, temperature=0.2, messages=[{"role": "user", "content":
                "Write a daily news brief of 3 to 5 bullet points from these headlines. Use neutral, factual, unbiased "
                "language, one sentence each, no opinions or speculation. Start each line with '- '.\n" + facts}])
            lines = [l.lstrip("-•* ").strip() for l in res.choices[0].message.content.splitlines() if l.strip().startswith(("-", "•", "*"))]
            if 3 <= len(lines) <= 5:
                return lines
        except Exception:
            st.warning("AI summary was unavailable, so a rule-based summary was created.")
    return fallback


# ---------- state ----------
def init():
    if "df" in st.session_state:
        return
    raw = pd.read_csv(DATA)
    raw["published"] = pd.Timestamp.now() - pd.to_timedelta(raw["hours_ago"], unit="h")
    raw["important"] = raw["important"].astype(bool)
    raw["category"] = [classify_keyword(f"{h} {d}") for h, d in zip(raw["headline"], raw["description"])]
    st.session_state.df = raw.drop(columns="hours_ago")
    st.session_state.pool = list(POOL)
    st.session_state.brief = None
    st.session_state.briefs = 0
    st.session_state.next_id = int(raw["id"].max()) + 1


def add_rows(rows):
    df = st.session_state.df
    cats = categorize([f"{h} {d}" for h, d, _ in rows])
    new = pd.DataFrame([{"id": st.session_state.next_id + i, "headline": h, "description": d, "source": s,
                         "published": pd.Timestamp.now(), "important": False, "category": c}
                        for i, ((h, d, s), c) in enumerate(zip(rows, cats))])
    st.session_state.next_id += len(rows)
    st.session_state.df = pd.concat([new, df], ignore_index=True)


def refresh():
    try:
        with st.spinner("Fetching latest headlines…"):
            time.sleep(0.8)
            rows = [st.session_state.pool.pop(0) for _ in range(min(2, len(st.session_state.pool)))]
            if rows:
                add_rows(rows)
                st.toast(f"{len(rows)} new headlines loaded", icon="✅")
            else:
                st.toast("You're up to date. No new headlines.", icon="ℹ️")
    except Exception as e:
        st.error(f"Could not refresh headlines: {e}")


def go(page):
    st.session_state.page = page


def filtered(df, cat=None, q="", cf="All"):
    if cat:
        df = df[df.category == cat]
    elif cf != "All":
        df = df[df.category == cf]
    if q.strip():
        m = df.headline.str.contains(q, case=False, regex=False) | df.description.str.contains(q, case=False, regex=False) \
            | df.source.str.contains(q, case=False, regex=False) | df.category.str.contains(q, case=False, regex=False)
        df = df[m]
    return df.sort_values("published", ascending=False)


# ---------- components ----------
def cards(df, cols=3, key="c"):
    if df.empty:
        st.info("No headlines found. Try a different search term or category.")
        return
    rows = list(df.itertuples())
    for i in range(0, len(rows), cols):
        for col, r in zip(st.columns(cols), rows[i:i + cols]):
            with col, st.container(border=True):
                st.markdown(f'<span class="tag" style="background:{CATS[r.category][1]}">{r.category}</span>'
                            f'<div class="hl">{r.headline}</div><div class="sub">{r.description}</div>'
                            f'<div class="sub" style="margin-top:8px">{r.source} · {r.published:%b %d, %I:%M %p}</div>',
                            unsafe_allow_html=True)
                with st.expander("Read More"):
                    st.write(r.description)
                    st.caption("Illustrative sample content. There is no external article to open.")


def brief_panel(df, key):
    with st.container(border=True):
        st.subheader(f"📝 Daily Brief · {dt.date.today():%A, %B %d, %Y}")
        b = st.session_state.brief
        if b:
            st.markdown("\n".join(f"- {x}" for x in b))
        else:
            st.caption("No brief yet. Click Generate to summarize today's most important headlines.")
        c1, c2 = st.columns([1, 1])
        if c1.button("⚙️ Generate Daily Brief", key=f"gen_{key}", type="primary"):
            try:
                with st.spinner("Generating brief…"):
                    st.session_state.brief = build_brief(df)
                    st.session_state.briefs += 1
                st.rerun()
            except Exception as e:
                st.error(str(e))
        if b:
            text = f"Daily Brief, {dt.date.today():%A, %B %d, %Y}\n" + "\n".join(f"• {x}" for x in b)
            c2.download_button("⬇️ Download Summary", text, "daily_brief.txt", key=f"dl_{key}")
            st.caption("Copy Summary: use the copy icon at the top right of the box below.")
            st.code(text, language=None)
        st.caption("Summaries restate headline facts only. Data shown is illustrative sample content.")


def charts(df):
    counts = df.category.value_counts().reindex(list(CATS), fill_value=0).rename_axis("Category").reset_index(name="Headlines")
    counts = counts[counts.Headlines > 0]
    scale = alt.Scale(domain=list(CATS), range=[v[1] for v in CATS.values()])
    pie = alt.Chart(counts).mark_arc(innerRadius=55).encode(
        theta="Headlines:Q", color=alt.Color("Category:N", scale=scale), tooltip=["Category", "Headlines"])
    bar = alt.Chart(counts).mark_bar(cornerRadiusEnd=4).encode(
        x="Headlines:Q", y=alt.Y("Category:N", sort="-x", title=None),
        color=alt.Color("Category:N", scale=scale, legend=None), tooltip=["Category", "Headlines"])
    a, b = st.columns(2)
    with a, st.container(border=True):
        st.subheader("Category distribution")
        st.altair_chart(pie.properties(height=320, width="container"))
    with b, st.container(border=True):
        st.subheader("Headlines per category")
        st.altair_chart(bar.properties(height=320, width="container"))


# ---------- layout ----------
init()
df = st.session_state.df

with st.sidebar:
    st.markdown("### 📰 Headline Categorizer")
    st.radio("Navigation", PAGES, key="page", format_func=lambda p: f"{ICON[p]}  {p}", label_visibility="collapsed")
    st.divider()
    st.checkbox("Use Groq AI (needs API key)", key="use_ai")
    if st.session_state.get("use_ai") and not get_client():
        st.text_input("Groq API key", type="password", key="manual_key", help="Or set GROQ_API_KEY in secrets.")
        if not st.session_state.get("manual_key"):
            st.caption("No key found. Keyword rules will be used.")
    st.download_button("⬇️ Export headlines (CSV)", df.to_csv(index=False), "headlines.csv")

page = st.session_state.get("page", "Dashboard")
t1, t2, t3, t4, t5 = st.columns([3.2, 2, 3, 0.6, 0.6])
t1.markdown("## News Headline Categorizer & Daily Brief")
t2.markdown(f"<div class='sub' style='padding-top:22px'>📅 {dt.date.today():%A, %B %d, %Y}</div>", unsafe_allow_html=True)
q = t3.text_input("Search", placeholder="🔍 Search headlines…", label_visibility="collapsed", key="q")
with t4.popover("🔔"):
    st.markdown("**Important today**")
    for r in df[df.important].sort_values("published", ascending=False).head(3).itertuples():
        st.write("•", r.headline)
with t5.popover("👤"):
    st.write("**Admin User**")
    if st.button("Reset sample data"):
        for k in ["df", "pool", "brief", "briefs", "next_id"]:
            st.session_state.pop(k, None)
        st.rerun()

if q.strip() and page in ("Dashboard", "Daily Brief"):
    page = "All Headlines"
    st.info(f"Showing search results for “{q}”. Clear the search box to return.")

if page == "Dashboard":
    c = st.columns(4)
    stats = [("📰 Total Headlines", len(df)), ("🗂️ Total Categories", f"{df.category.nunique()} / {len(CATS)}"),
             ("⭐ Today's Important News", int(df.important.sum())), ("📝 Daily Briefs Generated", st.session_state.briefs)]
    for col, (lab, val) in zip(c, stats):
        with col, st.container(border=True):
            st.metric(lab, val)
    left, right = st.columns([3, 2])
    with left:
        brief_panel(df, "dash")
    with right, st.container(border=True):
        st.subheader("⭐ Top Headlines")
        for i, r in enumerate(df[df.important].sort_values("published", ascending=False).head(5).itertuples(), 1):
            st.markdown(f"**{i}. {r.headline}**  \n<span class='sub'>{r.source} · {r.category}</span>", unsafe_allow_html=True)
    st.subheader("News Categories")
    for i in range(0, len(CATS), 5):
        for col, (name, (ico, color, _)) in zip(st.columns(5), list(CATS.items())[i:i + 5]):
            with col, st.container(border=True):
                st.markdown(f"<div style='font-size:26px'>{ico}</div><b>{name}</b><div class='sub'>{(df.category == name).sum()} headlines</div>", unsafe_allow_html=True)
                st.button("View News →", key=f"v_{name}", on_click=go, args=(name,))
    charts(df)
    h1, h2 = st.columns([4, 1])
    h1.subheader("Latest News Headlines")
    if h2.button("🔄 Refresh news", key="rf1"):
        refresh()
        st.rerun()
    cards(filtered(df).head(6))

elif page == "All Headlines":
    f1, f2 = st.columns([3, 1])
    cf = f1.selectbox("Filter by category", ["All", *CATS], label_visibility="collapsed")
    if f2.button("🔄 Refresh news", key="rf2"):
        refresh()
        st.rerun()
    with st.expander("➕ Categorize a new headline"):
        nh = st.text_input("Headline", key="nh")
        nd = st.text_input("Short description (optional)", key="nd")
        if st.button("Categorize & add"):
            if nh.strip():
                add_rows([(nh.strip(), nd.strip() or "User-added headline.", "Manual entry")])
                st.success("Headline added and categorized.")
                st.rerun()
            else:
                st.error("Please enter a headline.")
    res = filtered(df, q=q, cf=cf)
    st.caption(f"{len(res)} headlines")
    cards(res)

elif page == "Daily Brief":
    brief_panel(df, "page")

else:
    st.subheader(f"{ICON[page]} {page}")
    sub = filtered(df, cat=page, q=q)
    st.caption(f"{len(sub)} headlines, categorized automatically")
    if st.button("🔄 Refresh news", key="rf3"):
        refresh()
        st.rerun()
    cards(sub)
