"""BriefReady logic: checklist, evidence check and gap check."""
import re

# key: (label, question to ask when it is missing)
CHECKLIST = {
    "purpose": ("Goal of the project", "What is the main goal of this project?"),
    "pages": ("Pages / screens", "Which pages or screens do you need?"),
    "features": ("Features", "Which features must it have?"),
    "content": ("Text and photos", "Who will provide the text and photos?"),
    "design": ("Design style", "Do you have colours or example designs you like?"),
    "deadline": ("Deadline", "By what date do you need it?"),
    "budget": ("Budget", "What is your budget?"),
    "done": ("Definition of done", "What must work for you to call it complete?"),
}


def clean(text):
    return re.sub(r"\s+", " ", text).strip().lower()


def build_brief(message, items):
    """Verify every AI item against the message, then add what is missing."""
    brief, found = [], set()
    for item in items:
        key = item["key"]
        if key not in CHECKLIST:
            continue
        label, default_question = CHECKLIST[key]
        quote = item.get("quote", "").strip()
        status = item["status"]
        question = item.get("question", "").strip()
        # No evidence, no "Confirmed"
        if not quote:
            continue
        if clean(quote) not in clean(message):
            status, quote = "Unclear", ""
        if status != "Confirmed":
            status = "Unclear"
            question = question or default_question
        else:
            question = ""
        found.add(key)
        brief.append({"label": label, "status": status, "detail": item["detail"],
                      "quote": quote, "question": question})
    for key, (label, question) in CHECKLIST.items():
        if key not in found:
            brief.append({"label": label, "status": "Missing", "detail": "Not mentioned",
                          "quote": "", "question": question})
    return brief