import streamlit as st

from agent import run_agent

st.set_page_config(page_title="BriefReady")
st.title("BriefReady")
st.caption("Turn a vague client request into a clear brief")


def analyse(text, project_type):
    previous = st.session_state.get("result")
    try:
        with st.spinner("The agent is working..."):
            brief, questions, log = run_agent(text, project_type)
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
    st.session_state.result = {"text": text, "type": project_type, "brief": brief,
                               "questions": questions, "log": log, "changes": changes}


project_type = st.selectbox("Project type", ["website", "mobile app", "design"])
message = st.text_area("Paste the client's message", height=150)

if st.button("Analyse", type="primary"):
    if message.strip():
        st.session_state.pop("result", None)
        analyse(message, project_type)
    else:
        st.warning("Please paste a message first.")

if "result" in st.session_state:
    st.divider()
    reply = st.text_area("Paste the client's reply", height=100)
    if st.button("Update brief") and reply.strip():
        analyse(st.session_state.result["text"] + "\nClient reply: " + reply,
                st.session_state.result["type"])

    result = st.session_state.result
    if result["changes"]:
        st.subheader("What changed")
        for change in result["changes"]:
            st.write("- " + change)

    for status, show in [("Confirmed", st.success), ("Unclear", st.warning), ("Missing", st.error)]:
        rows = [r for r in result["brief"] if r["status"] == status]
        st.subheader(f"{status} ({len(rows)})")
        for row in rows:
            text = f"**{row['label']}:** {row['detail']}"
            if row["quote"]:
                text += f'\n\nClient said: "{row["quote"]}"'
            show(text)

    st.subheader("Questions for the client")
    lines = [f"{i}. {q}" for i, q in enumerate(result["questions"], 1)]
    st.code("\n".join(lines) or "No questions", language=None)

    with st.expander("Agent steps"):
        for step in result["log"]:
            st.write(step)