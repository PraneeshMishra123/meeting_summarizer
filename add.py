import html
import json
import os
import subprocess
import tempfile

import imageio_ffmpeg
import streamlit as st
from groq import Groq

st.set_page_config(page_title="Meeting Summarizer", page_icon="🎙️", layout="wide")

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
#MainMenu, footer, header { visibility: hidden; }
.block-container { max-width: 1040px; padding-top: 2.2rem; padding-bottom: 4rem; }

.hero h1 { font-size: 3.3rem; font-weight: 800; letter-spacing: -.03em; line-height: 1.05; color: #fff; margin: 0; }
.hero p { color: rgba(255,255,255,.78); font-size: 1.08rem; margin: .6rem 0 1.4rem; }

.glass {
  background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.2); border-radius: 22px;
  padding: 1.2rem 1.4rem; margin: .8rem 0; box-shadow: 0 10px 40px rgba(30,10,90,.25);
  backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
}
.glass h3 { margin: 0 0 .75rem; font-size: 1.05rem; font-weight: 600; color: #fff; }
.glass ul { margin: 0; padding-left: 1.1rem; color: rgba(255,255,255,.93); line-height: 1.7; }
.glass li { margin-bottom: .35rem; }
.lead { font-size: 1.12rem; line-height: 1.75; color: #fff; margin: 0; }
.muted { color: rgba(255,255,255,.65); margin: 0; }

.rhero { position: relative; padding-top: 1.6rem; }
.wm { position: absolute; right: .5rem; top: -.4rem; font-size: 11rem; font-weight: 800; line-height: 1;
      color: rgba(255,255,255,.1); pointer-events: none; }
.src { display: inline-block; background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.25);
       color: #fff; border-radius: 999px; padding: .25rem .9rem; font-size: .85rem; font-weight: 500; position: relative; }
.rtitle { font-size: 2.7rem; font-weight: 800; letter-spacing: -.02em; line-height: 1.1; color: #fff;
          max-width: 78%; margin: .7rem 0 0; position: relative; }

.tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin: 1.2rem 0 .4rem; }
.tile { border-radius: 20px; padding: 1.1rem 1rem; text-align: center; background: rgba(255,255,255,.12);
        border: 1px solid rgba(255,255,255,.2); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); }
.tile .l { font-size: .92rem; color: rgba(255,255,255,.82); }
.tile .n { font-size: 2.7rem; font-weight: 800; line-height: 1.15; color: #fff; }
.tile.coral { background: #f2503f; border-color: #f2503f; }
.tile.white { background: #fff; border-color: #fff; }
.tile.white .l { color: #5d5a78; }
.tile.white .n { color: #14102e; }

.th, .tr { display: grid; grid-template-columns: 2.6fr 1fr 1fr .9fr; gap: 12px; align-items: center; }
.th { color: rgba(255,255,255,.7); font-size: .85rem; padding: 0 1.1rem; margin-bottom: .45rem; }
.tr { background: rgba(255,255,255,.14); border-radius: 16px; padding: .85rem 1.1rem; margin-bottom: .55rem; color: #fff; }
.tr .task { font-weight: 600; }
.pill { display: inline-block; border-radius: 999px; padding: .15rem .9rem; font-size: .8rem; font-weight: 700; }
.pill.high { background: #f2503f; color: #fff; }
.pill.medium { background: #fff; color: #14102e; }
.pill.low { background: rgba(255,255,255,.22); color: #fff; }
@media (max-width: 640px) {
  .th { display: none; } .tr { grid-template-columns: 1fr 1fr; } .tr .task { grid-column: 1 / -1; }
  .rtitle { max-width: 100%; font-size: 2rem; } .wm { font-size: 7rem; }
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
div[data-baseweb="input"], div[data-baseweb="textarea"], div[data-baseweb="input"] > div, div[data-baseweb="textarea"] > div {
  background: rgba(255,255,255,.12) !important; border-radius: 16px; border-color: rgba(255,255,255,.25) !important;
}
textarea, input { color: #fff !important; }
textarea::placeholder, input::placeholder { color: rgba(255,255,255,.55) !important; }

.stTabs [data-baseweb="tab-list"] { gap: 6px; background: rgba(255,255,255,.12); border-radius: 999px; padding: 5px;
  width: fit-content; border: 1px solid rgba(255,255,255,.18); }
.stTabs [data-baseweb="tab"] { border-radius: 999px; padding: .4rem 1.3rem; height: auto; font-weight: 600; }
.stTabs [aria-selected="true"] { background: #fff; }
.stTabs [aria-selected="true"] p { color: #14102e; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }
[data-testid="stExpander"] { background: rgba(255,255,255,.1); border: 1px solid rgba(255,255,255,.2); border-radius: 18px; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

SYSTEM = """You are an expert chief of staff who turns raw meeting transcripts and chat logs into precise, trustworthy notes.

Rules:
- Use only what is in the text. Never invent facts, names, owners or deadlines.
- Speech-to-text may misspell names; use the most consistent spelling.
- An action item is something a person committed to do or was clearly assigned. Vague wishes ("someone should look at X") are open questions, not action items.
- owner: the responsible person, or null if unclear. deadline: exactly as said (e.g. "Friday", "next week"), or null.
- priority: "high" if urgent or blocking, "low" if explicitly optional, otherwise "medium".
- decisions: only things the group clearly agreed or settled.
- open_questions: unresolved issues, risks, or vague follow-ups with no owner.
- key_points: 3-6 complete, specific sentences on the most important topics discussed.
- summary: a 3-5 sentence executive summary that someone who missed the meeting could act on.
- title: a short descriptive title (max 8 words).
- Write in the same language as the transcript.

Reply with JSON only, in exactly this shape:
{"title": "", "summary": "", "key_points": [""], "decisions": [""], "action_items": [{"task": "", "owner": null, "deadline": null, "priority": "medium"}], "open_questions": [""]}
Use empty lists when there is nothing."""


def transcribe(client, file):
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
    return client.audio.transcriptions.create(
        file=("audio.mp3", audio), model="whisper-large-v3-turbo", temperature=0
    ).text


def analyze(client, text):
    reply = client.chat.completions.create(
        model="openai/gpt-oss-120b",  # shortcut: Groq retires models often, update this name if you get a 404
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": "Transcript:\n\n" + text}],
        temperature=0.2,
    ).choices[0].message.content
    d = json.loads(reply[reply.index("{") : reply.rindex("}") + 1])
    assert d.get("summary"), "model reply had no summary"
    return {
        "title": d.get("title") or "Meeting summary",
        "summary": d["summary"],
        "key_points": d.get("key_points") or [],
        "decisions": d.get("decisions") or [],
        "action_items": d.get("action_items") or [],
        "open_questions": d.get("open_questions") or [],
    }


def e(s):
    return html.escape(str(s))


def card(title, body):
    st.markdown(f'<div class="glass"><h3>{title}</h3>{body}</div>', unsafe_allow_html=True)


def bullets(items):
    if not items:
        return '<p class="muted">Nothing noted.</p>'
    return "<ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>"


def row(a):
    p = str(a.get("priority") or "medium").lower()
    return (
        f'<div class="tr"><div class="task">{e(a.get("task", ""))}</div>'
        f'<div>{e(a.get("owner") or "Unassigned")}</div><div>{e(a.get("deadline") or "None")}</div>'
        f'<div><span class="pill {e(p)}">{e(p.title())}</span></div></div>'
    )


def to_markdown(d):
    def lines(items):
        return "\n".join(f"- {i}" for i in items) or "- None"

    rows = "\n".join(
        f"| {a.get('task', '')} | {a.get('owner') or '-'} | {a.get('deadline') or '-'} | {a.get('priority') or 'medium'} |"
        for a in d["action_items"]
    )
    return (
        f"# {d['title']}\n\n## Summary\n{d['summary']}\n\n## Key points\n{lines(d['key_points'])}\n\n"
        f"## Decisions\n{lines(d['decisions'])}\n\n## Action items\n| Task | Owner | Deadline | Priority |\n"
        f"|---|---|---|---|\n{rows}\n\n## Open questions\n{lines(d['open_questions'])}\n"
    )


st.markdown(
    '<div class="hero"><h1>Meeting<br>Summarizer</h1>'
    "<p>Drop in a recording or paste a chat. Get a clear summary, decisions and action items.</p></div>",
    unsafe_allow_html=True,
)

key = os.getenv("GROQ_API_KEY") or st.text_input("Groq API key (free)", type="password", help="Get one at console.groq.com/keys")


def run(get_text, source):
    if not key:
        st.error("Add your Groq API key above first.")
        return
    try:
        client = Groq(api_key=key)
        with st.spinner("Processing the input..."):
            text = get_text(client)
        if len(text.strip()) < 20:
            raise ValueError("No speech or text found to summarize.")
        with st.spinner("Writing your summary..."):
            st.session_state.result = (analyze(client, text), text, source)
    except Exception as ex:
        st.session_state.pop("result", None)
        st.error(f"Something went wrong: {ex}")


tab_audio, tab_text = st.tabs(["🎧  Recording", "💬  Paste text"])
with tab_audio:
    file = st.file_uploader(
        "Upload a recording",
        type=["mp3", "mp4", "wav", "m4a", "webm", "ogg", "txt"],
        label_visibility="collapsed",
    )
    if st.button("Summarize recording", disabled=not file):
        run(lambda c: file.getvalue().decode("utf-8", "ignore") if file.name.endswith(".txt") else transcribe(c, file), file.name)
with tab_text:
    pasted = st.text_area(
        "Paste text",
        height=220,
        label_visibility="collapsed",
        placeholder="Paste a transcript, WhatsApp/Slack chat or rough notes here...",
    )
    if st.button("Summarize text", disabled=len(pasted.strip()) < 20):
        run(lambda c: pasted, "Pasted text")

if "result" in st.session_state:  # kept in session so the download buttons don't wipe the results
    d, text, source = st.session_state.result
    n = len(d["action_items"])
    st.markdown(
        f'<div class="rhero"><div class="wm">{n}</div><span class="src">{e(source)}</span>'
        f'<div class="rtitle">{e(d["title"])}</div></div>'
        f'<div class="tiles">'
        f'<div class="tile coral"><div class="l">Action items</div><div class="n">{n}</div></div>'
        f'<div class="tile"><div class="l">Decisions</div><div class="n">{len(d["decisions"])}</div></div>'
        f'<div class="tile white"><div class="l">Open questions</div><div class="n">{len(d["open_questions"])}</div></div></div>',
        unsafe_allow_html=True,
    )
    card("Summary", f'<p class="lead">{e(d["summary"])}</p>')
    c1, c2 = st.columns(2)
    with c1:
        card("Key points", bullets(d["key_points"]))
    with c2:
        card("Decisions", bullets(d["decisions"]))
    head = '<div class="th"><div>Task</div><div>Owner</div><div>Deadline</div><div>Priority</div></div>'
    card("Action items", head + "".join(row(a) for a in d["action_items"]) if n else '<p class="muted">No action items found.</p>')
    if d["open_questions"]:
        card("Open questions", bullets(d["open_questions"]))
    with st.expander("Full transcript"):
        st.write(text)
    c1, c2 = st.columns(2)
    c1.download_button("Download report (.md)", to_markdown(d), "meeting-summary.md")
    c2.download_button("Download data (.json)", json.dumps(d, indent=2), "meeting-summary.json")
