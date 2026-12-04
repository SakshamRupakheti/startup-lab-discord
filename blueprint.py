"""Startup Lab's channel map, access groups and operating documents."""
import unicodedata

SERVER_NAME = "Startup Lab"
LEADS = ("Studio Lead", "Co-Founder")
BUILDERS = (*LEADS, "Core Builder")
COLORS = {
    "Studio Lead": 0xBA924E, "Co-Founder": 0xAA78AE, "Core Builder": 0x458F86,
    "Engineer": 0x517BC1, "Product Designer": 0xB87593, "Researcher": 0x8472B3,
    "Growth & Business": 0x649262, "Mentor": 0xB07F62, "Guest": 0x78838E,
}
BASE = {
    "01 — HEADQUARTERS": ("welcome", "studio-manifesto", "announcements", "introductions"),
    "02 — STUDIO FLOOR": ("general", "daily-standups", "weekly-goals", "decisions", "blockers"),
    "03 — IDEA INCUBATOR": ("idea-dump", "idea-validation", "market-research", "pitch-room"),
    "04 — PRODUCT & ENGINEERING": ("engineering", "product-design", "ai-and-research", "code-review", "tech-resources"),
    "05 — BUSINESS & OPERATIONS": ("growth-and-marketing", "business-models", "funding", "legal-and-operations"),
    "06 — SHIP ROOM": ("demo-day", "product-launches", "postmortems"),
    "07 — LEADERSHIP (RESTRICTED)": ("studio-strategy", "team-management", "studio-finances"),
    "08 — COWORKING (VOICE)": ("Deep Work", "Brainstorming", "Meeting Room", "The Lounge"),
}
LEADERSHIP = "07 — LEADERSHIP (RESTRICTED)"
PROJECT_PREFIX = "Project · "
PROJECT_CHANNELS = ("overview", "roadmap", "development", "design", "research",
                    "business", "bugs-and-feedback", "Project Meeting Room")
VOICE = {*BASE["08 — COWORKING (VOICE)"], "Project Meeting Room"}
PUBLIC_READ = {"welcome", "studio-manifesto"}
READ_ONLY = PUBLIC_READ | {"announcements"}


def project_label(name):
    name = unicodedata.normalize("NFC", " ".join(name.split()))
    if not 1 <= len(name) <= 70 or not name[0].isalnum():
        raise ValueError("Use a startup name of 1–70 characters beginning with a letter or digit.")
    if any(not (c.isalnum() or c in " .&'-") for c in name):
        raise ValueError("Use letters, digits, spaces, periods, ampersands, apostrophes or hyphens.")
    return PROJECT_PREFIX + name


FORUMS = {
    "idea-dump": ("Problem / audience / evidence / smallest test / owner / review date. Open one post per idea.",
                  ["New idea", "Testing", "Parked"]),
    "product-design": ("One design question per post. Link the brief or prototype, state the constraint, and name the decision owner.",
                       ["Brief", "Critique", "Decision"]),
    "bugs-and-feedback": ("One issue per post. Include affected version, expected and observed behavior, impact, and a redacted example.",
                          ["Bug", "Feedback", "Verified"]),
}

# Each record lives in a normal text channel so its stable byline survives forum archiving.
DOCUMENTS = [
    ("welcome", "welcome", "Welcome to Startup Lab", """**Think. Build. Ship.**
Start with #studio-manifesto. A Studio Lead confirms your access. Once you can see #introductions, post your name, the problem you are working on, and one way teammates can help.
Project access is separate. Ask your project lead to confirm your assignment. Keep customer details in the assigned workspace."""),
    ("studio-manifesto", "manifesto", "How we build", """Start with a specific person and an observable problem. Before building, write down what evidence would change your mind.
Give each experiment an owner, a deadline, and a decision. Share a working artifact at Demo Day. Capture consequential choices in #decisions so the next builder can pick up the work."""),
    ("studio-manifesto", "guidelines", "Working together in confidence", """Treat studio conversations, code, recordings, financials, and customer research as private. Get the owner's permission before sharing outside the assigned team. Redact identifying details from studio-wide updates.
Keep tokens and credentials in an approved secret store. Ask before recording. Critique the work with specific evidence. Report an accidental disclosure or conduct issue privately to a Studio Lead."""),
    ("pitch-room", "idea", "Idea submission", """Open one submission in #idea-dump. Use the problem as the title.
**User and moment** — Who experiences this, and when?
**Evidence** — What did you observe? Link a redacted source.
**Alternative** — How do they solve it today?
**Smallest test** — Name the riskiest assumption, success threshold, owner, and review date."""),
    ("idea-validation", "validation", "Startup validation", """**Before the test** — Write one falsifiable hypothesis. Define the target segment, recruitment method, time limit, and threshold for proceeding.
**During** — Record observations separately from interpretations. Count refusals and failed trials alongside successes.
**At review** — Report sample size, result, bias, and cost. Choose proceed, revise, or stop. Name the owner and date of the next decision."""),
    ("daily-standups", "standup", "Daily standup", """**Shipped** — Link yesterday's artifact or state what changed.
**Today** — Name one observable outcome.
**Blocked** — Tag the person who can help and say when you need a decision. Move extended discussion to a thread or #blockers."""),
    ("weekly-goals", "weekly", "Weekly progress report", """**Week ending / owner** — Identify the team and reporting period.
**Commitment → result** — Compare the planned outcome to the evidence.
**Learning** — What changed your interpretation?
**Next week** — Name one deliverable, accountable person, and due date. Flag any decision needed from leadership."""),
    ("product-launches", "launch", "Product launch checklist", """Before announcing a release, confirm:
☐ Owner, audience, release scope, and success measure are recorded.
☐ Critical flows, access controls, and recovery path have been tested.
☐ Support contact, monitoring, and rollback trigger are ready.
☐ Customer-facing copy and any data disclosures have an owner.
Post the release link, rollout window, on-call owner, and first metrics review."""),
    ("decisions", "decision", "Decision record", """**Decision / date / owner**
**Context** — What constraint or evidence forced the choice?
**Options** — Record the serious alternatives and trade-offs.
**Choice** — State the commitment and who implements it.
**Revisit if** — Set a trigger or review date. Link superseding decisions back to this record."""),
    ("demo-day", "demo", "Demo Day submission", """Post your project, presenter, and demo link. Give the audience one sentence about the user problem.
Show the shortest working path. State what changed since the last demo, one measurement or observation, and one specific question for reviewers. Share a recording only with participants' permission."""),
    ("postmortems", "postmortem", "Project postmortem", """**Expected / actual** — Compare the intended outcome with the evidence.
**Timeline** — Record the decisions and signals available at the time.
**Contributors** — Describe technical and process conditions without assigning blame.
**Follow-through** — For each change, name an owner, due date, and verification step. Set a review date and link the resulting work."""),
]


def document(key, title, body):
    return f"## {title}\n{body}\n-# Startup Lab · {key}"
