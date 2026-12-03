"""Controlled vocabularies: the single source of truth for validation, the engine and the questionnaire UI."""
from __future__ import annotations

# --- Part A: where the student is now --------------------------------------------------------------------
LEVELS: dict[str, str] = {
    "class10": "Class 10 (studying or just finished)",
    "intermediate": "Intermediate / Class 11–12",
    "diploma": "Diploma (Polytechnic)",
    "iti": "ITI",
    "degree": "Bachelor's degree",
    "working": "Graduated / working",
}
STATUSES: dict[str, str] = {"studying": "Currently studying", "completed": "Completed"}
LEVELS_WITH_STATUS = ("intermediate", "diploma", "iti", "degree")

INTER_GROUPS: dict[str, str] = {
    "inter_mpc": "MPC – Maths, Physics, Chemistry",
    "inter_bipc": "BiPC – Biology, Physics, Chemistry",
    "inter_mec": "MEC – Maths, Economics, Commerce",
    "inter_cec": "CEC – Civics, Economics, Commerce",
    "inter_hec": "HEC – History, Economics, Civics (Humanities)",
}
DIPLOMA_BRANCHES: dict[str, str] = {
    "dip_cse": "Computer Engineering",
    "dip_ece": "Electronics & Communication",
    "dip_eee": "Electrical & Electronics",
    "dip_mech": "Mechanical",
    "dip_civil": "Civil",
    "dip_auto": "Automobile",
}
ITI_TRADES: dict[str, str] = {"iti_electrician": "Electrician", "iti_mechanic": "Fitter / Mechanic"}
DEGREES: dict[str, str] = {
    "btech_cse": "B.Tech – Computer Science",
    "btech_ece": "B.Tech – Electronics",
    "btech_eee": "B.Tech – Electrical",
    "btech_mech": "B.Tech – Mechanical",
    "btech_civil": "B.Tech – Civil",
    "bsc_science": "B.Sc – Maths / Physics / Chemistry",
    "bsc_life": "B.Sc – Life sciences",
    "bca": "BCA",
    "mbbs": "MBBS",
    "bpharm": "B.Pharm",
    "bsc_nursing": "B.Sc Nursing",
    "bsc_agri": "B.Sc Agriculture",
    "bcom": "B.Com",
    "bba": "BBA",
    "ba_eco": "BA Economics",
    "ba_humanities": "BA – English / History / Political Science",
    "ba_psych": "BA / B.Sc Psychology",
    "ba_journalism": "BA Journalism & Mass Communication",
    "ballb": "BA LLB",
    "bdes": "B.Des",
    "other_degree": "Other degree",
}
MARKS: dict[str, str] = {
    "above_90": "90% or more",
    "75_90": "75–90%",
    "60_75": "60–75%",
    "below_60": "Below 60%",
    "unknown": "Prefer not to say",
}

# --- Part B: what the student wants ------------------------------------------------------------------------
DOMAINS: dict[str, str] = {
    "tech": "Technology & IT",
    "engineering": "Core engineering",
    "health": "Medicine & healthcare",
    "science": "Science & research",
    "agri": "Agriculture, environment & animals",
    "commerce": "Commerce, finance & banking",
    "business": "Business & management",
    "law_gov": "Law, government & public service",
    "defence": "Defence, aviation & marine",
    "design": "Design, arts & animation",
    "media": "Media, writing & communication",
    "education": "Education & social work",
    "hospitality": "Hospitality, travel & sports",
}

# Activities map onto Holland's RIASEC codes: Realistic, Investigative, Artistic, Social, Enterprising, Conventional.
ACTIVITIES: dict[str, str] = {
    "fixing": "Fixing, building or repairing things",
    "outdoors": "Working outdoors or being physically active",
    "experiments": "Doing experiments and finding out how things work",
    "puzzles": "Solving maths problems and puzzles",
    "computers": "Working with computers and technology",
    "drawing": "Drawing, designing or decorating",
    "writing": "Reading, writing or storytelling",
    "performing": "Performing, photography or making videos",
    "helping": "Helping, teaching or caring for people",
    "serving": "Serving the country or the public",
    "leading": "Leading teams, persuading or selling",
    "business": "Starting or running a business",
    "organising": "Organising records, numbers or money",
}
ACTIVITY_RIASEC: dict[str, dict[str, float]] = {
    "fixing": {"R": 1.0},
    "outdoors": {"R": 1.0, "S": 0.2},
    "experiments": {"I": 1.0, "R": 0.3},
    "puzzles": {"I": 1.0, "C": 0.3},
    "computers": {"I": 0.7, "R": 0.4, "C": 0.3},
    "drawing": {"A": 1.0},
    "writing": {"A": 0.8, "S": 0.3},
    "performing": {"A": 1.0, "E": 0.3},
    "helping": {"S": 1.0},
    "serving": {"S": 0.6, "E": 0.6, "R": 0.2},
    "leading": {"E": 1.0, "S": 0.2},
    "business": {"E": 1.0, "C": 0.3},
    "organising": {"C": 1.0},
}
RIASEC_LABELS = {"R": "practical, hands-on", "I": "investigative", "A": "creative", "S": "helping people",
                 "E": "leading and persuading", "C": "organised, detail-oriented"}

PRIORITIES: dict[str, str] = {
    "salary": "High salary",
    "security": "Job security (e.g. government job)",
    "creativity": "Creative freedom",
    "helping": "Helping people and society",
    "early_earning": "Start earning early",
    "abroad": "Opportunities abroad",
    "own_business": "Running my own business",
}

# --- Part C: what the student knows (self-rated 1-5) ------------------------------------------------------
SUBJECTS: dict[str, str] = {
    "maths": "Maths",
    "physics": "Physics",
    "chemistry": "Chemistry",
    "biology": "Biology",
    "computers": "Computers",
    "accounts": "Accounts & economics",
    "english": "English & languages",
    "social": "History, civics & social studies",
    "drawing": "Drawing & art",
}
STRENGTHS: dict[str, str] = {
    "communication": "Speaking & communication",
    "problem_solving": "Logical problem solving",
    "creativity": "Creativity & imagination",
    "leadership": "Leadership",
    "empathy": "Patience & caring for others",
    "hands_on": "Practical, hands-on work",
    "fitness": "Physical fitness & stamina",
    "organisation": "Organisation & attention to detail",
}
SKILLS: dict[str, str] = {**SUBJECTS, **STRENGTHS}
RATING_LABELS: dict[str, str] = {"1": "Weak", "2": "Below average", "3": "Average", "4": "Good", "5": "Excellent"}
DEFAULT_RATING = 3

# --- Part D: limits -----------------------------------------------------------------------------------------
STUDY_YEARS: dict[str, str] = {
    "short": "Up to 3 more years",
    "medium": "4–5 more years",
    "long": "6 or more years is fine",
}
STUDY_YEAR_LIMITS = {"short": 3.0, "medium": 5.0, "long": 99.0}
BUDGETS: dict[str, str] = {
    "low": "Low – government colleges and scholarships",
    "medium": "Medium",
    "high": "High – private colleges are fine",
}
ENVIRONMENTS: dict[str, str] = {
    "office": "Office / desk",
    "remote": "From home / flexible",
    "outdoors": "Outdoors / in the field",
    "site": "Factory, plant or construction site",
    "hospital": "Hospital or clinic",
    "lab": "Laboratory",
    "studio": "Studio / creative space",
    "classroom": "Classroom / with communities",
    "travel": "Travelling (ships, aircraft, hotels)",
}

LIMITS = {"domains": 4, "activities": 5, "priorities": 3, "environments": 2}
