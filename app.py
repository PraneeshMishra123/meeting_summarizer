import html
import json
import os
import re
import subprocess
import tempfile
import time
from datetime import datetime, timedelta, timezone

import imageio_ffmpeg
import streamlit as st
from groq import Groq

TZ = timezone(timedelta(hours=5, minutes=30))  # shortcut: India time, change the offset for your region
MODEL = "openai/gpt-oss-120b"  # shortcut: Groq retires models often, update this name if you get a 404
SAME = "Same as the recording"
AUTO = "Auto-detect"
OTHER = "Other..."
LANG_CODES = {"English": "en", "Hindi": "hi", "Telugu": "te", "Tamil": "ta", "Kannada": "kn", "Malayalam": "ml",
              "Marathi": "mr", "Bengali": "bn", "Gujarati": "gu", "Punjabi": "pa", "Urdu": "ur", "Spanish": "es",
              "French": "fr", "German": "de", "Portuguese": "pt", "Italian": "it", "Russian": "ru", "Arabic": "ar",
              "Turkish": "tr", "Chinese": "zh", "Japanese": "ja", "Korean": "ko", "Indonesian": "id",
              "Vietnamese": "vi", "Thai": "th"}
LANGS = [SAME] + list(LANG_CODES) + [OTHER]
PALETTE = ["#f2503f", "#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f472b6"]

st.set_page_config(page_title="Meeting Summarizer", page_icon="🎙️", layout="wide", initial_sidebar_state="expanded")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, .stApp, button, input, textarea { font-family: 'Inter', sans-serif !important; }
.stApp {
  background:
    radial-gradient(900px 500px at 22% 12%, rgba(244,114,182,.45), transparent 60%),
    linear-gradient(135deg, #5b2bd6 0%, #a63fc0 40%, #5a3fd6 72%, #2f78e8 100%);
  background-attachment: fixed;
}
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"], [data-testid="stDecoration"] { display: none; }
.block-container { max-width: 1040px; padding-top: 2.2rem; padding-bottom: 4rem; }

[data-testid="stSidebar"] { background: rgba(24,10,70,.55); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); border-right: 1px solid rgba(255,255,255,.14); }
[data-testid="stSidebar"] > div, [data-testid="stSidebarContent"] { background: transparent; }
.sh { font-size: 1.05rem; font-weight: 700; color: #fff; margin: .4rem 0 .8rem; display: flex; justify-content: space-between; align-items: center; }
.count { background: rgba(255,255,255,.18); border-radius: 999px; font-size: .75rem; padding: .05rem .65rem; font-weight: 600; }
.st-key-hist div.stButton > button { width: 100%; justify-content: flex-start; text-align: left; background: rgba(255,255,255,.1);
  border: 1px solid rgba(255,255,255,.18); border-radius: 14px; padding: .65rem .85rem; font-weight: 500; height: auto; min-height: 0; box-shadow: none; }
.st-key-hist div.stButton > button p { text-align: left; margin: 0; font-size: .85rem; line-height: 1.45; color: rgba(255,255,255,.75); }
.st-key-hist div.stButton > button strong { color: #fff; }
.st-key-hist div.stButton > button[kind="primary"], .st-key-hist div.stButton > button[data-testid="stBaseButton-primary"] { background: rgba(255,255,255,.26); border-color: #fff; }

.hero h1 { font-size: 3.3rem; font-weight: 800; letter-spacing: -.03em; line-height: 1.05; color: #fff; margin: 0; }
.hero p { color: rgba(255,255,255,.78); font-size: 1.08rem; margin: .6rem 0 1.4rem; }

.glass {
  background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.2); border-radius: 22px;
  padding: 1.2rem 1.4rem; margin: .8rem 0; box-shadow: 0 10px 40px rgba(30,10,90,.25);
  backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
}
.glass h3, .glass summary { margin: 0 0 .75rem; font-size: 1.05rem; font-weight: 600; color: #fff; }
.glass summary { cursor: pointer; margin-bottom: 0; }
.glass[open] summary { margin-bottom: .75rem; }
.glass ul { margin: 0; padding-left: 1.1rem; color: rgba(255,255,255,.93); line-height: 1.7; }
.glass li { margin-bottom: .35rem; }
.lead { font-size: 1.1rem; line-height: 1.8; color: #fff; margin: 0; }
.muted { color: rgba(255,255,255,.65); margin: 0; }
.grid2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin: .8rem 0; }
.grid2 .glass { margin: 0; }

.rhero { position: relative; padding-top: 1.6rem; }
.wm { position: absolute; right: .5rem; top: -.4rem; font-size: 11rem; font-weight: 800; line-height: 1; color: rgba(255,255,255,.1); pointer-events: none; }
.src { display: inline-block; background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.25); color: #fff;
       border-radius: 999px; padding: .25rem .9rem; font-size: .85rem; font-weight: 500; position: relative; margin-right: .4rem; }
.rtitle { font-size: 2.7rem; font-weight: 800; letter-spacing: -.02em; line-height: 1.1; color: #fff; max-width: 78%; margin: .7rem 0 0; position: relative; }
.meta { display: flex; gap: 1.1rem; flex-wrap: wrap; color: rgba(255,255,255,.72); font-size: .88rem; margin-top: .7rem; }
.tldr { margin-top: .6rem; color: rgba(255,255,255,.92); font-size: 1.08rem; line-height: 1.6; }

.convo { max-height: 440px; overflow-y: auto; padding-right: .5rem; }
.line { display: flex; gap: .75rem; padding: .6rem 0; border-top: 1px solid rgba(255,255,255,.1); }
.line:first-child { border-top: 0; padding-top: 0; }
.av { flex: none; width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: .8rem; font-weight: 700; color: #fff; }
.sp { font-weight: 700; font-size: .82rem; color: rgba(255,255,255,.8); margin-bottom: .1rem; }
.tx1 { color: #fff; line-height: 1.55; }
.tx2 { color: #bfe0ff; line-height: 1.55; margin-top: .15rem; }

.tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin: 1.2rem 0 .4rem; }
.tile { border-radius: 20px; padding: 1.1rem 1rem; text-align: center; background: rgba(255,255,255,.12);
        border: 1px solid rgba(255,255,255,.2); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); }
.tile .l { font-size: .92rem; color: rgba(255,255,255,.82); }
.tile .n { font-size: 2.7rem; font-weight: 800; line-height: 1.15; color: #fff; }
.tile.coral { background: #f2503f; border-color: #f2503f; }
.tile.white { background: #fff; border-color: #fff; }
.tile.white .l { color: #5d5a78; }
.tile.white .n { color: #14102e; }

.topic { border-top: 1px solid rgba(255,255,255,.12); padding: .75rem 0; }
.topic:first-child { border-top: 0; padding-top: 0; }
.tn { font-weight: 700; color: #fff; }
.td { color: rgba(255,255,255,.85); margin-top: .25rem; line-height: 1.65; }

.bar { display: flex; gap: 4px; height: 10px; margin: .1rem 0 .4rem; }
.bar span { display: block; border-radius: 4px; }
.s-high { background: #f2503f; } .s-medium { background: #fff; } .s-low { background: rgba(255,255,255,.35); }
.legend { display: flex; gap: 1.2rem; color: rgba(255,255,255,.7); font-size: .8rem; margin-bottom: 1rem; }
.th, .tr { display: grid; grid-template-columns: 2.6fr 1fr 1fr .9fr; gap: 12px; align-items: center; }
.th { color: rgba(255,255,255,.7); font-size: .85rem; padding: 0 1.1rem; margin-bottom: .45rem; }
.tr { background: rgba(255,255,255,.14); border-radius: 16px; padding: .85rem 1.1rem; margin-bottom: .55rem; color: #fff; }
.tr .task { font-weight: 600; }
.ctx { color: rgba(255,255,255,.7); font-size: .85rem; margin-top: .2rem; }
.pill { display: inline-block; border-radius: 999px; padding: .15rem .9rem; font-size: .8rem; font-weight: 700; }
.pill.high { background: #f2503f; color: #fff; }
.pill.medium { background: #fff; color: #14102e; }
.pill.low { background: rgba(255,255,255,.22); color: #fff; }
.chip { display: inline-flex; align-items: center; gap: .5rem; background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.2);
        border-radius: 999px; padding: .25rem .9rem .25rem .3rem; margin: 0 .4rem .4rem 0; font-size: .9rem; color: #fff; }
.tx { color: rgba(255,255,255,.88); line-height: 1.7; }
.glass.hl { border-color: rgba(242,80,63,.65); box-shadow: 0 10px 40px rgba(242,80,63,.18); }
.kp { display: flex; gap: .8rem; align-items: flex-start; background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.25);
      border-left: 4px solid #f2503f; border-radius: 14px; padding: .8rem 1rem; margin-bottom: .6rem; line-height: 1.65; color: #fff; }
.kn { flex: none; width: 26px; height: 26px; border-radius: 50%; background: #f2503f; color: #fff; font-weight: 800; font-size: .85rem;
      display: flex; align-items: center; justify-content: center; margin-top: .1rem; }
mark { background: rgba(255,214,102,.3); color: #fff; font-weight: 600; padding: .05em .3em; border-radius: 6px; }
@media (max-width: 760px) {
  .grid2 { grid-template-columns: 1fr; } .th { display: none; } .tr { grid-template-columns: 1fr 1fr; } .tr > div:first-child { grid-column: 1 / -1; }
  .rtitle { max-width: 100%; font-size: 2rem; } .wm { font-size: 7rem; } .hero h1 { font-size: 2.4rem; }
}

div.stButton > button, div.stDownloadButton > button {
  background: #f2503f; color: #fff; border: 0; border-radius: 14px; padding: .7rem 1.6rem; font-weight: 700;
  box-shadow: 0 8px 24px rgba(242,80,63,.4); transition: transform .15s;
}
div.stButton > button:hover { transform: translateY(-1px); color: #fff; }
div.stButton > button:disabled { opacity: .45; box-shadow: none; color: #fff; }
div.stDownloadButton > button { background: #fff; color: #14102e; box-shadow: none; }
div.stDownloadButton > button:hover { color: #14102e; transform: translateY(-1px); }
[data-testid="stFileUploaderDropzone"] { background: rgba(255,255,255,.1) !important; border: 1.5px dashed rgba(255,255,255,.55) !important; border-radius: 18px; }
[data-testid="stFileUploaderDropzone"] button { background: rgba(255,255,255,.2); color: #fff; border: 0; box-shadow: none; }
div[data-baseweb="input"], div[data-baseweb="textarea"], div[data-baseweb="input"] > div, div[data-baseweb="textarea"] > div, div[data-baseweb="select"] > div {
  background: rgba(255,255,255,.12) !important; border-radius: 16px; border-color: rgba(255,255,255,.25) !important; }
textarea, input { color: #fff !important; }
textarea::placeholder, input::placeholder { color: rgba(255,255,255,.55) !important; }
.stTabs [data-baseweb="tab-list"] { gap: 6px; background: rgba(255,255,255,.12); border-radius: 999px; padding: 5px; width: fit-content; border: 1px solid rgba(255,255,255,.18); }
.stTabs [data-baseweb="tab"] { border-radius: 999px; padding: .4rem 1.3rem; height: auto; font-weight: 600; }
.stTabs [aria-selected="true"] { background: #fff; }
.stTabs [aria-selected="true"] p { color: #14102e; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }
[data-testid="stExpander"] { background: rgba(255,255,255,.1); border: 1px solid rgba(255,255,255,.2); border-radius: 18px; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def system_prompt(lang):
    language = "the same language as the transcript" if lang == SAME else lang
    return f"""You are an expert chief of staff who turns raw meeting transcripts and chat logs into precise, trustworthy, detailed notes.

Rules:
- Use only what is in the text. Never invent facts, names, owners or deadlines.
- Speech-to-text may misspell names; use the most consistent spelling.
- The text may mix several languages (for example Hindi and English in one sentence). Understand all of them.
- An action item is something a person committed to do or was clearly assigned. Vague wishes ("someone should look at X") are open questions, not action items.
- owner: the responsible person, or null if unclear. deadline: exactly as said (e.g. "Friday", "next week"), or null.
- priority: "high" if urgent or blocking, "low" if explicitly optional, otherwise "medium".
- action item context: one short sentence on why it matters or what it depends on.
- decisions: only things the group clearly agreed or settled.
- risks: blockers, dependencies or things that could go wrong that were mentioned or clearly implied by the discussion.
- open_questions: unresolved issues or vague follow-ups with no owner.
- next_steps: what happens next, in order, including follow-up meetings or check-ins.
- topics: each distinct subject discussed, with 3-5 sentences of detail (reasons, numbers, positions, who raised what).
- key_points: 5-8 complete, specific sentences with the most important takeaways. People read these first.
- summary: a thorough narrative in 3 paragraphs (10-14 sentences). Paragraph 1: the purpose and context. Paragraph 2: how the discussion went, in order, with positions, reasons, concerns and numbers. Paragraph 3: what was concluded, who owns what, and what happens next. Separate the paragraphs with a blank line.
- In summary and key_points, wrap the most important phrases (decisions, owners, dates, numbers, blockers) in double asterisks like **this**: about 2-4 per summary paragraph and 1-2 per key point. Use asterisks nowhere else.
- tldr: one sentence, at most 25 words.
- title: a short descriptive title (max 8 words). meeting_type: a short label such as "Status update", "Planning" or "Client call". tone: one or two words.
- participants: names of people who spoke or were clearly involved; an empty list if unknown.
- Write every text value in {language}. Keep the JSON keys in English.

Reply with JSON only, in exactly this shape:
{{"title": "", "tldr": "", "summary": "", "meeting_type": "", "tone": "", "participants": [""],
 "topics": [{{"topic": "", "details": ""}}], "key_points": [""], "decisions": [""],
 "action_items": [{{"task": "", "owner": null, "deadline": null, "priority": "medium", "context": ""}}],
 "risks": [""], "open_questions": [""], "next_steps": [""]}}
Use empty lists when there is nothing."""


def transcribe(client, file, spoken=AUTO):
    # Shrinks any audio/video to small mono mp3 first, so big mp4s fit Groq's 25 MB free limit.
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "in" + os.path.splitext(file.name)[1])
        out = os.path.join(d, "out.mp3")
        with open(src, "wb") as f:
            f.write(file.getvalue())
        r = subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", out],
            capture_output=True,
        )
        if r.returncode:
            raise ValueError("Couldn't read audio from this file. Is it a valid recording?")
        with open(out, "rb") as f:
            audio = f.read()
    if len(audio) > 25 * 1024 * 1024:  # shortcut: no chunking, ~100 min max at 32 kbps
        raise ValueError("Recording is too long for the free tier (about 100 minutes max).")
    hint = {"language": LANG_CODES[spoken]} if spoken in LANG_CODES else {}
    last = None
    for model in ("whisper-large-v3", "whisper-large-v3-turbo"):  # shortcut: more accurate model first, fall back if unavailable
        try:
            return client.audio.transcriptions.create(file=("audio.mp3", audio), model=model, temperature=0, **hint).text
        except Exception as ex:
            last = ex
    raise last


def strs(v):
    return [str(x) for x in v] if isinstance(v, list) else []


def analyze(client, text, lang):
    reply = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": system_prompt(lang)}, {"role": "user", "content": "Transcript:\n\n" + text}],
        temperature=0.2,
    ).choices[0].message.content
    d = json.loads(reply[reply.index("{") : reply.rindex("}") + 1])
    assert d.get("summary"), "model reply had no summary"
    topics = d.get("topics") if isinstance(d.get("topics"), list) else []
    actions = d.get("action_items") if isinstance(d.get("action_items"), list) else []
    return {
        "title": d.get("title") or "Meeting summary",
        "tldr": d.get("tldr") or "",
        "summary": str(d["summary"]),
        "meeting_type": d.get("meeting_type") or "",
        "tone": d.get("tone") or "",
        "participants": strs(d.get("participants")),
        "topics": [t if isinstance(t, dict) else {"topic": str(t), "details": ""} for t in topics],
        "key_points": strs(d.get("key_points")),
        "decisions": strs(d.get("decisions")),
        "action_items": [a if isinstance(a, dict) else {"task": str(a)} for a in actions],
        "risks": strs(d.get("risks")),
        "open_questions": strs(d.get("open_questions")),
        "next_steps": strs(d.get("next_steps")),
    }


def parse_dialogue(raw):
    lines = []
    for line in raw.splitlines():
        p = [x.strip() for x in line.split("||")]
        if len(p) >= 2 and p[1]:
            lines.append({"speaker": p[0], "text": p[1], "translation": p[2] if len(p) > 2 else ""})
    return lines


def dialogue(client, text, lang):
    """Every spoken line in order, with the speaker when the text makes it clear, plus a translation if asked."""
    fallback = [{"speaker": "", "text": s, "translation": ""} for s in re.split(r"(?<=[.!?\u0964])\s+", text.strip()) if s.strip()]
    if len(text.split()) > 3500:  # shortcut: very long meetings skip this pass to stay inside free rate limits
        return fallback
    translate = lang != SAME
    fmt = "Speaker || original text || translation" if translate else "Speaker || original text"
    rules = (
        f"Rewrite this transcript as a dialogue, one line per speaking turn or sentence, in the original order.\n"
        f"Format each line exactly as: {fmt}\n"
        "Rules:\n"
        "- Keep the original wording. Only fix obvious speech-to-text typos and add punctuation. Never add, drop or reorder content.\n"
        "- The text may mix languages. Keep each line in the language it was spoken.\n"
        "- Speaker: use a name only when the text makes it clear who is speaking (a 'Name:' label, an introduction, or someone being addressed). Otherwise write - .\n"
    )
    if translate:
        rules += f"- Translation: translate each line into {lang}. Leave the translation empty if the line is already in {lang}.\n"
    rules += "- Output only the lines, nothing else."
    try:
        raw = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": rules}, {"role": "user", "content": text}],
            temperature=0,
        ).choices[0].message.content
        return parse_dialogue(raw) or fallback
    except Exception:
        return fallback


def e(s):
    return html.escape(str(s)).replace("\n", "<br>")  # no raw newlines, or markdown would break the HTML block


def hl(s):
    return re.sub(r"\*\*(.+?)\*\*", r"<mark>\1</mark>", e(s))  # **phrase** from the model becomes a highlight


def key_card(items):
    if not items:
        return ""
    rows = "".join(f'<div class="kp"><span class="kn">{i}</span><div>{hl(p)}</div></div>' for i, p in enumerate(items, 1))
    return f'<div class="glass hl"><h3>Key points</h3>{rows}</div>'


def plain(s):
    return "".join(c for c in str(s) if c not in "*_`[]<>#\n")


def card(title, body):
    return f'<div class="glass"><h3>{title}</h3>{body}</div>'


def bullets(items):
    if not items:
        return '<p class="muted">Nothing noted.</p>'
    return "<ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>"


def topic_list(items):
    return "".join(
        f'<div class="topic"><div class="tn">{e(t.get("topic", ""))}</div><div class="td">{e(t.get("details", ""))}</div></div>'
        for t in items
    )


def row(a):
    p = str(a.get("priority") or "medium").lower()
    ctx = f'<div class="ctx">{e(a["context"])}</div>' if a.get("context") else ""
    return (
        f'<div class="tr"><div><div class="task">{e(a.get("task", ""))}</div>{ctx}</div>'
        f'<div>{e(a.get("owner") or "Unassigned")}</div><div>{e(a.get("deadline") or "No deadline")}</div>'
        f'<div><span class="pill {e(p)}">{e(p.title())}</span></div></div>'
    )


def priority_bar(items):
    n = {"high": 0, "medium": 0, "low": 0}
    for a in items:
        p = str(a.get("priority") or "medium").lower()
        n[p if p in n else "medium"] += 1
    segs = "".join(f'<span class="s-{k}" style="flex:{v}"></span>' for k, v in n.items() if v)
    legend = "".join(f"<span>{k.title()} {v}</span>" for k, v in n.items())
    return f'<div class="bar">{segs}</div><div class="legend">{legend}</div>'


def tile(cls, label, n):
    return f'<div class="tile {cls}"><div class="l">{label}</div><div class="n">{n}</div></div>'


def convo_card(lines):
    out = []
    for ln in lines:
        sp = ln.get("speaker") or ""
        named = sp not in ("", "-")
        color = PALETTE[sum(map(ord, sp)) % len(PALETTE)] if named else "rgba(255,255,255,.25)"
        name = f'<div class="sp">{e(sp)}</div>' if named else ""
        tr = f'<div class="tx2">{e(ln["translation"])}</div>' if ln.get("translation") else ""
        out.append(
            f'<div class="line"><span class="av" style="background:{color}">{e(sp[:1].upper()) if named else "&bull;"}</span>'
            f'<div>{name}<div class="tx1">{e(ln.get("text", ""))}</div>{tr}</div></div>'
        )
    body = "".join(out) or '<p class="muted">No dialogue found.</p>'
    return f'<details class="glass" open><summary>Conversation &middot; {len(lines)} lines</summary><div class="convo">{body}</div></details>'


def page(sel):
    d, text = sel["data"], sel["text"]
    n = len(d["action_items"])
    words = len(text.split())
    bits = [e(sel["when"]), f"{words:,} words", f"~{max(1, round(words / 130))} min of talk"]
    if d["tone"]:
        bits.append(f"Tone: {e(d['tone'])}")
    kind = f'<span class="src">{e(d["meeting_type"])}</span>' if d["meeting_type"] else ""
    parts = [
        f'<div class="rhero"><div class="wm">{n}</div><span class="src">{e(sel["source"])}</span>{kind}<div class="rtitle">{e(d["title"])}</div></div>',
        '<div class="meta">' + "".join(f"<span>{b}</span>" for b in bits) + "</div>",
    ]
    if d["tldr"]:
        parts.append(f'<div class="tldr">{e(d["tldr"])}</div>')
    parts += [
        convo_card(sel.get("dialogue") or []),
        '<div class="tiles">',
        tile("coral", "Action items", n),
        tile("", "Decisions", len(d["decisions"])),
        tile("white", "Open questions", len(d["open_questions"])),
        "</div>",
        key_card(d["key_points"]),
        card("Summary", f'<p class="lead">{hl(d["summary"])}</p>'),
    ]
    if d["topics"]:
        parts.append(card("Topics discussed", topic_list(d["topics"])))
    parts.append(f'<div class="grid2">{card("Decisions", bullets(d["decisions"]))}{card("Risks and blockers", bullets(d["risks"]))}</div>')
    if n:
        head = '<div class="th"><div>Task</div><div>Owner</div><div>Deadline</div><div>Priority</div></div>'
        parts.append(card("Action items", priority_bar(d["action_items"]) + head + "".join(row(a) for a in d["action_items"])))
    else:
        parts.append(card("Action items", '<p class="muted">No action items found.</p>'))
    parts.append(f'<div class="grid2">{card("Open questions", bullets(d["open_questions"]))}{card("Next steps", bullets(d["next_steps"]))}</div>')
    if d["participants"]:
        chips = "".join(f'<span class="chip"><span class="av" style="background:{PALETTE[sum(map(ord, p)) % len(PALETTE)]};width:24px;height:24px;font-size:.72rem">{e(p[:1].upper())}</span>{e(p)}</span>' for p in d["participants"])
        parts.append(card("Participants", chips))
    return "".join(parts)


def to_markdown(sel):
    d = sel["data"]

    def lines(items):
        return "\n".join(f"- {i}" for i in items) or "- None"

    rows = "\n".join(
        f"| {a.get('task', '')} | {a.get('owner') or '-'} | {a.get('deadline') or '-'} | {a.get('priority') or 'medium'} | {a.get('context') or ''} |"
        for a in d["action_items"]
    )
    topics = "\n".join(f"- **{t.get('topic', '')}**: {t.get('details', '')}" for t in d["topics"]) or "- None"
    convo = "\n".join(
        f"- **{ln.get('speaker') if ln.get('speaker') not in ('', '-', None) else 'Speaker'}:** {ln.get('text', '')}"
        + (f"  \n  _{ln['translation']}_" if ln.get("translation") else "")
        for ln in sel.get("dialogue") or []
    ) or "- None"
    return (
        f"# {d['title']}\n\n_{d['tldr']}_\n\n## Conversation\n{convo}\n\n## Summary\n{d['summary']}\n\n## Topics discussed\n{topics}\n\n"
        f"## Key points\n{lines(d['key_points'])}\n\n## Decisions\n{lines(d['decisions'])}\n\n"
        f"## Action items\n| Task | Owner | Deadline | Priority | Context |\n|---|---|---|---|---|\n{rows}\n\n"
        f"## Risks and blockers\n{lines(d['risks'])}\n\n## Open questions\n{lines(d['open_questions'])}\n\n"
        f"## Next steps\n{lines(d['next_steps'])}\n\n## Participants\n{', '.join(d['participants']) or 'Unknown'}\n"
    )


if "hist" not in st.session_state:
    st.session_state.hist = []  # shortcut: lives in this browser session only, use Export history to keep it
hist = st.session_state.hist

with st.sidebar:
    st.markdown(f'<div class="sh">Previous summaries <span class="count">{len(hist)}</span></div>', unsafe_allow_html=True)
    with st.container(key="hist"):
        if st.button("+ New summary", key="new", type="primary" if not st.session_state.get("sel") else "secondary"):
            st.session_state.sel = None
            st.rerun()
        for h in hist:
            label = f"**{plain(h['data']['title'])}**  \n{h['when']} · {len(h['data']['action_items'])} actions"
            if st.button(label, key="h" + h["id"], type="primary" if h["id"] == st.session_state.get("sel") else "secondary"):
                st.session_state.sel = h["id"]
                st.rerun()
    with st.expander("Export or restore"):
        st.download_button("Export history", json.dumps(hist), "meeting-history.json", disabled=not hist)
        up = st.file_uploader("Restore a history file", type=["json"], key="restore")
        if up:
            try:
                have = {h["id"] for h in hist}
                new = [i for i in json.loads(up.getvalue()) if i["id"] not in have]
            except Exception:
                st.error("That isn't a valid history file.")
            else:
                if new:
                    hist.extend(new)
                    hist.sort(key=lambda h: h["id"], reverse=True)
                    st.rerun()

st.markdown(
    '<div class="hero"><h1>Meeting<br>Summarizer</h1>'
    "<p>Drop in a recording or paste a chat. Get the full conversation, a clear summary, decisions and action items.</p></div>",
    unsafe_allow_html=True,
)

key = os.getenv("GROQ_API_KEY") or st.text_input("Groq API key (free)", type="password", help="Get one at console.groq.com/keys")
c1, c2 = st.columns(2)
spoken = c1.selectbox("Language spoken in the recording", [AUTO] + list(LANG_CODES),
                      help="Auto-detect works for most recordings. If people mix languages, pick the main one.")
lang = c2.selectbox("Summary language", LANGS,
                    help="The summary, key points and action items are written in this language, and every spoken line is translated into it.")
if lang == OTHER:
    lang = st.text_input("Which language?", placeholder="e.g. Odia, Nepali, Swahili").strip() or SAME


def run(get_text, source):
    if not key:
        st.error("Add your Groq API key above first.")
        return
    ok = False
    try:
        client = Groq(api_key=key)
        with st.spinner("Processing the input..."):
            text = get_text(client)
        if len(text.strip()) < 20:
            raise ValueError("No speech or text found to summarize.")
        with st.spinner("Writing your summary..."):
            data = analyze(client, text, lang)
        with st.spinner("Building the conversation..."):
            lines = dialogue(client, text, lang)
        item = {"id": str(time.time_ns()), "when": datetime.now(TZ).strftime("%d %b %Y, %H:%M"), "source": source,
                "data": data, "text": text, "dialogue": lines}
        hist.insert(0, item)
        st.session_state.sel = item["id"]
        ok = True
    except Exception as ex:
        st.error(f"Something went wrong: {ex}")
    if ok:
        st.rerun()  # redraw so the new item shows up in the history list


tab_audio, tab_text = st.tabs(["Recording", "Paste text"])
with tab_audio:
    file = st.file_uploader(
        "Upload a recording",
        type=["mp3", "mp4", "wav", "m4a", "webm", "ogg", "txt"],
        label_visibility="collapsed",
    )
    if st.button("Summarize recording", disabled=not file):
        run(lambda c: file.getvalue().decode("utf-8", "ignore") if file.name.endswith(".txt") else transcribe(c, file, spoken), file.name)
with tab_text:
    pasted = st.text_area(
        "Paste text",
        height=220,
        label_visibility="collapsed",
        placeholder="Paste a transcript, WhatsApp/Slack chat or rough notes here...",
    )
    if st.button("Summarize text", disabled=len(pasted.strip()) < 20):
        run(lambda c: pasted, "Pasted text")

sel = next((h for h in hist if h["id"] == st.session_state.get("sel")), None)
if sel:
    st.markdown(page(sel), unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    c1.download_button("Download report (.md)", to_markdown(sel), "meeting-summary.md")
    c2.download_button("Download data (.json)", json.dumps(sel, indent=2), "meeting-summary.json")
    with st.expander("Full transcript"):
        st.markdown(f'<div class="tx">{e(sel["text"])}</div>', unsafe_allow_html=True)
