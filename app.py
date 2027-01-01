import html
import io
import re
from xml.sax.saxutils import escape

import streamlit as st
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate

from agent import PRIORITY, run_agent
from core import CHECKLIST

STATUSES = ["Confirmed", "Unclear", "Missing"]
DEFAULTS = {label: question for label, question in CHECKLIST.values()}

st.set_page_config(page_title="BriefReady")
st.title("BriefReady")
st.caption("Turn a vague client request into a clear brief. Remove personal data before pasting.")
state = st.session_state


def analyse(text, project_type):
    previous = state.get("result")
    try:
        with st.spinner("The agent is working..."):
            brief, _, log = run_agent(text, project_type)
    except Exception as error:
        st.error(f"Could not analyse: {error}")
        return
    changes = []
    if previous:
        old = {r["label"]: r for r in previous["brief"]}
        for row in brief:
            before = old[row["label"]]
            if (before["status"], before["quote"]) != (row["status"], row["quote"]):
                changes.append(f"{row['label']}: {before['status']} -> {row['status']} ({row['detail']})")
                if state.edits.get(row["label"]) != "removed":
                    state.edits.pop(row["label"], None)
    state.result = {"text": text, "type": project_type, "brief": brief,
                    "log": log, "changes": changes}


def current_rows():
    """AI brief with the user's edits and removals applied."""
    rows = []
    for row in state.result["brief"]:
        edit = state.edits.get(row["label"])
        if edit == "removed":
            continue
        if edit:
            status, detail = edit
            question = "" if status == "Confirmed" else row["question"] or DEFAULTS[row["label"]]
            row = {**row, "status": status, "detail": detail, "question": question, "edited": True}
        rows.append(row)
    return rows


def questions_for(rows):
    ordered = sorted(rows, key=lambda r: PRIORITY.index(r["label"]))
    return [r["question"] for r in ordered if r["question"]]


def highlighted(text, quote):
    match = None
    if quote:
        match = re.search(r"\s+".join(map(re.escape, quote.split())), text, re.IGNORECASE)
    if match:
        a, b = match.span()
        body = (html.escape(text[:a]) + "<mark>" + html.escape(text[a:b]) + "</mark>"
                + html.escape(text[b:]))
    else:
        body = html.escape(text)
    return body.replace("\n", "<br>")


def make_pdf(rows, questions):
    styles = getSampleStyleSheet()
    buffer = io.BytesIO()

    def para(text, style="Normal"):
        return Paragraph(escape(text.replace("\u20b9", "Rs. ")), styles[style])

    story = [para("BriefReady - Project Brief", "Title")]
    for status in STATUSES:
        story.append(para(status, "Heading2"))
        chosen = [r for r in rows if r["status"] == status]
        for r in chosen:
            story.append(para(f"{r['label']}: {r['detail']}" + (" (edited)" if r.get("edited") else "")))
            if r["quote"]:
                story.append(para(f'Client said: "{r["quote"]}"', "Italic"))
        if not chosen:
            story.append(para("None"))
    story.append(para("Questions for the client", "Heading2"))
    story += [para(f"{i}. {q}") for i, q in enumerate(questions, 1)] or [para("None")]
    SimpleDocTemplate(buffer).build(story)
    return buffer.getvalue()


state.setdefault("edits", {})
project_type = st.selectbox("Project type", ["website", "mobile app", "design"])
message = st.text_area("Paste the client's message", height=150)

if st.button("Analyse", type="primary"):
    if message.strip():
        state.pop("result", None)
        state.pop("source", None)
        state.edits = {}
        analyse(message, project_type)
    else:
        st.warning("Please paste a message first.")

if "result" in state:
    st.divider()
    reply = st.text_area("Paste the client's reply", height=100)
    if st.button("Update brief") and reply.strip():
        analyse(state.result["text"] + "\nClient reply: " + reply, state.result["type"])

    result = state.result
    if result["changes"]:
        st.subheader("What changed")
        for change in result["changes"]:
            st.write("- " + change)

    rows = current_rows()
    for status, show in zip(STATUSES, [st.success, st.warning, st.error]):
        chosen = [r for r in rows if r["status"] == status]
        st.subheader(f"{status} ({len(chosen)})")
        for row in chosen:
            label = row["label"]
            text = f"**{label}:** {row['detail']}" + (" _(edited by you)_" if row.get("edited") else "")
            if row["quote"]:
                text += f'\n\nClient said: "{row["quote"]}"'
            show(text)
            if row["quote"] and st.button("Show source", key=f"source-{label}"):
                state.source = row["quote"]
            with st.expander(f"Edit: {label}"):
                new_status = st.selectbox("Status", STATUSES, index=STATUSES.index(status),
                                          key=f"status-{label}")
                new_detail = st.text_input("Detail", row["detail"], key=f"detail-{label}")
                if st.button("Save", key=f"save-{label}"):
                    if new_status == "Confirmed" and not row["quote"]:
                        st.error("No client evidence, so this cannot be Confirmed.")
                    else:
                        state.edits[label] = (new_status, new_detail)
                        st.rerun()
                if st.button("Remove", key=f"remove-{label}"):
                    state.edits[label] = "removed"
                    st.rerun()

    questions = questions_for(rows)
    st.subheader("Questions for the client")
    lines = [f"{i}. {q}" for i, q in enumerate(questions, 1)]
    st.code("\n".join(lines) or "No questions", language=None)

    st.download_button("Download brief as PDF", make_pdf(rows, questions),
                       file_name="project_brief.pdf", mime="application/pdf")

    with st.expander("Agent steps"):
        for step in result["log"]:
            st.write(step)

    st.sidebar.subheader("Client message")
    st.sidebar.markdown(highlighted(result["text"], state.get("source")), unsafe_allow_html=True)
