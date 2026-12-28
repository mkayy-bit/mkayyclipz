import hmac
import json
import re
import time

import streamlit as st
from google import genai
from google.genai import errors, types

MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
CHUNK, OVERLAP = 20 * 60, 90

PROMPT = """Watch this section of the video, picture and sound. Find strong
standalone clips of 20-60 seconds: controversial opinions, personal
revelations, conflicts, business lessons, emotional moments and exciting
reactions. Each clip starts at its hook (one short, complete, punchy sentence)
and must make sense from there. Never choose an opening that changes what the
speaker meant. Give times in seconds from the start of the FULL video. Reply
with a JSON array of objects with keys: category, start (where the hook
begins), end, hook (its exact words), transcript (the words spoken from start
to end), score (1-100), why (one sentence)."""


def stamp(s):
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02}:{s % 60:02}"


def ask(client, contents):
    config = types.GenerateContentConfig(response_mime_type="application/json")
    for model in MODELS:
        for wait in (15, None):
            try:
                return client.models.generate_content(
                    model=model, contents=contents, config=config).text
            except errors.APIError as err:
                if err.code not in (429, 500, 503):
                    raise
                if wait:
                    time.sleep(wait)
    raise RuntimeError("Google is busy or your limit is used up. Try later.")


def find_clips(vid, length):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    clips = []
    for start in range(0, length, CHUNK - OVERLAP):
        end = min(start + CHUNK, length)
        video = types.Part(
            file_data=types.FileData(
                file_uri=f"https://www.youtube.com/watch?v={vid}"),
            video_metadata=types.VideoMetadata(
                start_offset=f"{start}s", end_offset=f"{end}s"))
        text = ask(client, types.Content(
            parts=[video, types.Part(text=PROMPT)]))
        clips += [c for c in json.loads(text)
                  if start <= c["start"] < c["end"] <= end]
        if end >= length:
            break
    kept = []
    for c in sorted(clips, key=lambda x: -x["score"]):
        if all(min(c["end"], k["end"]) - max(c["start"], k["start"])
               < (c["end"] - c["start"]) / 2 for k in kept):
            kept.append(c)
    return kept[:10]


st.set_page_config(page_title="Mkayy Clipper", page_icon="🎬")
st.title("🎬 Mkayy Clipper")
st.caption("Owned by Mkayy")

if not st.session_state.get("ok"):
    password = st.text_input("Password", type="password")
    if st.button("Enter"):
        if hmac.compare_digest(password.encode(),
                               st.secrets["APP_PASSWORD"].encode()):
            st.session_state.ok = True
            st.rerun()
        st.error("Wrong password.")
    st.stop()

link = st.text_input("YouTube link")
minutes = st.number_input("Video length in minutes (round up)", 1, 240, 10)

if st.button("Find clips", type="primary"):
    match = re.search(r"(?:v=|youtu\.be/|shorts/|live/)([\w-]{11})", link)
    if not match:
        st.error("That doesn't look like a YouTube link.")
    else:
        try:
            with st.spinner("Watching the video. This can take a few minutes..."):
                st.session_state.result = (
                    match[1], find_clips(match[1], int(minutes) * 60))
        except Exception as err:
            st.session_state.pop("result", None)
            st.error(f"Something went wrong: {err}")

if "result" in st.session_state:
    vid, clips = st.session_state.result
    if not clips:
        st.info("No strong clips found.")
    for n, c in enumerate(clips, 1):
        st.subheader(f"Clip {n}: {stamp(c['start'])} to {stamp(c['end'])}")
        st.write(f"**{c['category'].title()}**, score {c['score']}. {c['why']}")
        st.write("**Hook:**")
        st.code(c["hook"], language=None, wrap_lines=True)
        with st.expander("Transcript"):
            st.write(c["transcript"])
        st.link_button("Watch from here",
                       f"https://youtu.be/{vid}?t={int(c['start'])}")
