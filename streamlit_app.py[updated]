import hmac
import json
import re
import time

import streamlit as st
from google import genai
from google.genai import errors, types

MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
CHUNK, OVERLAP = 20 * 60, 90

PROMPT = """You are an extremely picky short-form editor. Watch this section,
picture and sound. Return only hot spots that stay gripping from the first
second to the last: bold opinions, surprising revelations, real conflict,
powerful lessons, raw emotion or big reactions. Reject anything with slow
setup, rambling, filler, ads or a weak ending. Returning an empty array is
correct when nothing is excellent; never return more than 3. Each clip is
20-60 seconds and makes sense on its own. Pick one hook inside it: the most
gripping 3-6 seconds, which must not mislead. Give times in seconds from the
start of the FULL video. Reply with a JSON array of objects with keys: start,
end, hook_start, hook_end, hook (exact words), score (1-100, where 90 or more
means exceptional), why (one sentence)."""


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
    clips, failed = [], []
    for start in range(0, length, CHUNK - OVERLAP):
        end = min(start + CHUNK, length)
        video = types.Part(
            file_data=types.FileData(
                file_uri=f"https://www.youtube.com/watch?v={vid}"),
            video_metadata=types.VideoMetadata(
                start_offset=f"{start}s", end_offset=f"{end}s"))
        try:
            found = json.loads(ask(client, types.Content(parts=[
                video, types.Part(text=PROMPT + f" This section runs from "
                                  f"{start} to {end} seconds.")])))
            clips += [c for c in found if c["score"] >= 85
                      and start <= c["start"] <= c["hook_start"]
                      < c["hook_end"] <= c["end"] <= end]
        except Exception as err:
            failed.append(f"{stamp(start)} to {stamp(end)} ({err})")
        if end >= length:
            break
    kept = []
    for c in sorted(clips, key=lambda x: -x["score"]):
        if all(min(c["end"], k["end"]) - max(c["start"], k["start"])
               < (c["end"] - c["start"]) / 2 for k in kept):
            kept.append(c)
    return kept[:8], failed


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
    vid, (clips, failed) = st.session_state.result
    for part in failed:
        st.warning(f"Could not check {part}")
    if not clips:
        st.info("No clip was strong enough in the sections checked.")
    for n, c in enumerate(clips, 1):
        st.subheader(f"Hot spot {n}: {stamp(c['start'])} to {stamp(c['end'])}")
        st.write(f"**Hook:** {stamp(c['hook_start'])} to {stamp(c['hook_end'])}")
        st.code(c["hook"], language=None, wrap_lines=True)
        st.write(f"Score {c['score']}. {c['why']}")
        st.link_button("Watch from here",
                       f"https://youtu.be/{vid}?t={int(c['start'])}")
