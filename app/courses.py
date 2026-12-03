"""Education pathway catalogue: every qualification a route can pass through.

Level 1 = after Class 10 (Intermediate / Diploma / ITI), level 2 = after Intermediate or Diploma (degrees and
professional courses), level 3 = after a degree (PG, competitive exams, certifications).
Durations are typical; costs are relative (government colleges are usually far cheaper than private ones).
"""
from __future__ import annotations

from dataclasses import dataclass

WILDCARD_INTER = "inter:any"
WILDCARD_DEGREE = "degree:any"
LATERAL_SUFFIX = "@lateral"
EXAM_WORDS = ("exam", "entrance", "cet", "neet", "jee", "clat", "nata", "ucee", "ibps", "upsc")
BRIDGE_STEPS = ("nios_12", WILDCARD_INTER, WILDCARD_DEGREE)  # steps that only unlock the next course


@dataclass(frozen=True)
class Course:
    id: str
    name: str
    level: int
    years: float
    entrance: str = ""
    cost: str = "low"          # low | medium | high
    competitive: int = 0       # 0 open/merit · 1 entrance exam · 2 highly competitive national exam
    prep: str = ""             # what to start doing now to get in

    @property
    def is_exam(self) -> bool:
        """True when entry needs a written exam (not just merit, a portfolio, an interview or open admission)."""
        return self.competitive > 0 or any(word in self.entrance.lower() for word in EXAM_WORDS)


_COURSES: tuple[Course, ...] = (
    # ---- Level 1: after Class 10 ------------------------------------------------------------------------
    Course("inter_mpc", "Intermediate MPC (Maths, Physics, Chemistry)", 1, 2,
           prep="Strengthen Class 10 maths and physics; start JEE/EAPCET foundation practice."),
    Course("inter_bipc", "Intermediate BiPC (Biology, Physics, Chemistry)", 1, 2,
           prep="Read NCERT Biology and Chemistry closely; start NEET foundation practice."),
    Course("inter_mec", "Intermediate MEC (Maths, Economics, Commerce)", 1, 2,
           prep="Learn accounting basics and practise commercial maths."),
    Course("inter_cec", "Intermediate CEC (Civics, Economics, Commerce)", 1, 2,
           prep="Read a newspaper daily and learn accounting and economics basics."),
    Course("inter_hec", "Intermediate HEC (History, Economics, Civics)", 1, 2,
           prep="Build a daily reading and note-making habit; follow current affairs."),
    Course("dip_cse", "Diploma in Computer Engineering", 1, 3, "Polytechnic entrance (e.g. POLYCET)",
           prep="Practise POLYCET maths; learn basic programming with free online courses."),
    Course("dip_ece", "Diploma in Electronics & Communication", 1, 3, "Polytechnic entrance (e.g. POLYCET)",
           prep="Practise POLYCET maths and physics; build simple circuits with a starter kit."),
    Course("dip_eee", "Diploma in Electrical & Electronics", 1, 3, "Polytechnic entrance (e.g. POLYCET)",
           prep="Practise POLYCET maths and physics; learn basic electrical safety and wiring."),
    Course("dip_mech", "Diploma in Mechanical Engineering", 1, 3, "Polytechnic entrance (e.g. POLYCET)",
           prep="Practise POLYCET maths and physics; spend time in a workshop or garage."),
    Course("dip_civil", "Diploma in Civil Engineering", 1, 3, "Polytechnic entrance (e.g. POLYCET)",
           prep="Practise POLYCET maths; visit construction sites and learn basic drawing."),
    Course("dip_auto", "Diploma in Automobile Engineering", 1, 3, "Polytechnic entrance (e.g. POLYCET)",
           prep="Practise POLYCET maths; learn how engines and EVs work with free videos."),
    Course("iti_electrician", "ITI – Electrician trade", 1, 2, "ITI admission (merit)",
           prep="Learn basic electrical safety and practise simple wiring under supervision."),
    Course("iti_mechanic", "ITI – Fitter / Mechanic trade", 1, 2, "ITI admission (merit)",
           prep="Spend time in a workshop and learn to use basic hand tools safely."),
    Course("nios_12", "Class 12 through open schooling (NIOS / State Open School)", 1, 1.5, "Open admission",
           prep="Register with NIOS or your State Open School and pick subjects that match the course you want next."),
    # ---- Level 2: after Intermediate / Diploma ----------------------------------------------------------
    Course("btech_cse", "B.Tech Computer Science", 2, 4, "JEE Main / State EAPCET", "medium", 1,
           "Practise JEE/EAPCET maths daily and learn Python basics."),
    Course("btech_ece", "B.Tech Electronics & Communication", 2, 4, "JEE Main / State EAPCET", "medium", 1,
           "Practise JEE/EAPCET physics and maths; build an Arduino project."),
    Course("btech_eee", "B.Tech Electrical & Electronics", 2, 4, "JEE Main / State EAPCET", "medium", 1,
           "Practise JEE/EAPCET physics and maths, especially electricity and magnetism."),
    Course("btech_mech", "B.Tech Mechanical Engineering", 2, 4, "JEE Main / State EAPCET", "medium", 1,
           "Practise JEE/EAPCET physics (mechanics) and learn a free CAD tool."),
    Course("btech_civil", "B.Tech Civil Engineering", 2, 4, "JEE Main / State EAPCET", "medium", 1,
           "Practise JEE/EAPCET maths and learn basic engineering drawing."),
    Course("barch", "B.Arch (Architecture)", 2, 5, "NATA / JEE Main Paper 2", "medium", 1,
           "Practise sketching daily and solve NATA aptitude papers."),
    Course("bsc_science", "B.Sc (Maths, Physics, Chemistry or Statistics)", 2, 3, "Merit / CUET-UG",
           prep="Revise Class 12 maths and science; prepare for CUET-UG."),
    Course("bsc_life", "B.Sc Life Sciences (Biotech, Microbiology, Zoology)", 2, 3, "Merit / CUET-UG",
           prep="Revise Class 12 biology and chemistry; prepare for CUET-UG."),
    Course("bca", "BCA (Computer Applications)", 2, 3, "Merit / CUET-UG",
           prep="Learn programming basics with free courses such as CS50 or freeCodeCamp."),
    Course("mbbs", "MBBS", 2, 5.5, "NEET-UG", "high", 2,
           "Take timed NEET mock tests weekly and analyse every mistake."),
    Course("bds", "BDS (Dental Surgery)", 2, 5, "NEET-UG", "high", 2,
           "Take timed NEET mock tests weekly; NCERT Biology is the core."),
    Course("bpharm", "B.Pharm (Pharmacy)", 2, 4, "State EAPCET / merit", "medium", 1,
           "Strengthen organic chemistry and practise EAPCET papers."),
    Course("bsc_nursing", "B.Sc Nursing", 2, 4, "State nursing entrance / NEET (some states)", "medium", 1,
           "Revise biology and volunteer at a clinic or health camp."),
    Course("bpt", "BPT (Physiotherapy)", 2, 4.5, "State entrance / merit", "medium", 1,
           "Revise human anatomy in biology and stay physically active."),
    Course("bsc_allied", "B.Sc Medical Lab Technology / Radiology", 2, 3, "Merit / state entrance",
           prep="Revise biology and chemistry practicals."),
    Course("bvsc", "B.V.Sc & A.H. (Veterinary Science)", 2, 5.5, "NEET-UG / state quota", "medium", 2,
           "Take NEET mock tests and spend time with animals at a shelter or farm."),
    Course("bsc_agri", "B.Sc Agriculture", 2, 4, "State EAPCET / ICAR AIEEA", competitive=1,
           prep="Revise biology and chemistry; visit a farm or Krishi Vigyan Kendra."),
    Course("bsc_nutrition", "B.Sc Nutrition & Dietetics", 2, 3, "Merit / CUET-UG",
           prep="Learn food groups and basic human physiology."),
    Course("bcom", "B.Com", 2, 3, "Merit / CUET-UG", prep="Practise accounting problems and read business news."),
    Course("bba", "BBA", 2, 3, "Merit / IPMAT / CUET-UG", "medium",
           prep="Read business news and practise quantitative aptitude."),
    Course("ba_eco", "BA Economics", 2, 3, "Merit / CUET-UG", prep="Read economics news and revise maths."),
    Course("ba_humanities", "BA (English, History or Political Science)", 2, 3, "Merit / CUET-UG",
           prep="Read widely and write a short essay every week."),
    Course("ba_psych", "BA / B.Sc Psychology", 2, 3, "Merit / CUET-UG",
           prep="Read introductory psychology and volunteer with a helpline or NGO."),
    Course("ba_journalism", "BA Journalism & Mass Communication", 2, 3, "Merit / CUET-UG", "medium",
           prep="Write for your school or college magazine and follow the news daily."),
    Course("ballb", "BA LLB (5-year integrated law)", 2, 5, "CLAT / AILET / State LAWCET", "medium", 1,
           "Practise CLAT legal reasoning and reading comprehension daily."),
    Course("bdes", "B.Des (Design – UI/UX, product, communication)", 2, 4, "NID DAT / UCEED", "high", 2,
           "Sketch daily and build a small portfolio; solve UCEED/NID past papers."),
    Course("bfd", "B.Des Fashion Design", 2, 4, "NIFT entrance", "high", 1,
           "Sketch outfits daily and build a fashion portfolio; solve NIFT past papers."),
    Course("b_interior", "B.Sc / B.Des Interior Design", 2, 3, "Merit / design aptitude test", "medium",
           prep="Sketch room layouts and learn a free 3D tool such as SketchUp."),
    Course("bsc_animation", "B.Sc Animation & VFX", 2, 3, "Merit / portfolio", "medium",
           prep="Practise drawing and learn Blender (free) to make a short animation."),
    Course("bfa", "BFA (Fine Arts)", 2, 4, "Merit / art aptitude test",
           prep="Draw or paint daily and keep a sketchbook portfolio."),
    Course("bhm", "BHM (Hotel Management)", 2, 4, "NCHM JEE", "medium", 1,
           prep="Practise NCHM JEE aptitude and English; try cooking and event volunteering."),
    Course("bsw", "BSW (Social Work)", 2, 3, "Merit / CUET-UG",
           prep="Volunteer with an NGO and keep a reflection journal."),
    Course("bpes", "B.P.E.S (Physical Education & Sports)", 2, 3, "Physical fitness test + merit",
           prep="Train daily in your sport and keep a fitness log."),
    Course("ca", "Chartered Accountancy (CA Foundation → Intermediate → Final)", 2, 4.5, "ICAI CA exams",
           "low", 2, "Register for CA Foundation and practise accounting and business maths daily."),
    Course("nda", "NDA (National Defence Academy) + service academy", 2, 4, "UPSC NDA exam + SSB interview",
           "low", 2, "Solve NDA maths and GAT papers and train for running, push-ups and endurance."),
    Course("cpl", "Commercial Pilot Licence (CPL) training", 2, 2, "DGCA exams + Class 1 medical", "high", 1,
           "Revise physics and maths and get a DGCA Class 2 medical check early."),
    Course("merchant_navy", "B.Sc Nautical Science / Marine Engineering", 2, 3, "IMU-CET", "high", 1,
           "Revise physics and maths, and learn to swim if you can't."),
    Course("cert_aviation", "Aviation & hospitality diploma (cabin crew)", 2, 1, "Interview + grooming", "medium",
           prep="Practise spoken English and customer-service roleplays."),
    # ---- Level 3: after a degree ------------------------------------------------------------------------
    Course("mba", "MBA", 3, 2, "CAT / XAT / State ICET", "medium", 1, "Practise CAT quant and reading daily."),
    Course("upsc", "UPSC Civil Services preparation", 3, 2, "UPSC CSE (Prelims, Mains, Interview)", competitive=2,
           prep="Read NCERTs (Class 6–12) and one newspaper daily; make notes against the UPSC syllabus."),
    Course("ssc_exam", "SSC / State PSC exam preparation", 3, 1, "SSC CGL / State PSC Group exams", competitive=1,
           prep="Solve previous SSC/PSC papers and practise reasoning and quant daily."),
    Course("bank_exam", "Bank exam preparation", 3, 1, "IBPS / SBI PO & Clerk", competitive=1,
           prep="Practise quant, reasoning and English with daily mock tests."),
    Course("cds_afcat", "CDS / AFCAT + officer training", 3, 1.5, "CDS / AFCAT + SSB interview", competitive=2,
           prep="Solve CDS/AFCAT papers and train for physical fitness."),
    Course("bed", "B.Ed", 3, 2, "B.Ed entrance + CTET/TET", prep="Tutor younger students and solve CTET papers."),
    Course("msc", "M.Sc / M.A. (postgraduate)", 3, 2, "IIT JAM / CUET-PG", competitive=1,
           prep="Revise core subjects and solve IIT JAM / CUET-PG papers."),
    Course("phd", "PhD", 3, 4, "CSIR/UGC-NET, GATE", competitive=1, prep="Read research papers in your area."),
    Course("ma_psych", "M.A. / M.Sc Psychology", 3, 2, "CUET-PG / merit",
           prep="Read introductory clinical and counselling psychology."),
    Course("ma_eco", "M.A. Economics", 3, 2, "CUET-PG / university entrance", competitive=1,
           prep="Practise micro- and macro-economics problems."),
    Course("llb", "LLB (3-year, after any degree)", 3, 3, "State LAWCET / DU LLB", competitive=1,
           prep="Practise legal reasoning and read landmark judgment summaries."),
    Course("pg_net", "Postgraduate degree + UGC-NET", 3, 2.5, "CUET-PG, then UGC-NET", competitive=1,
           prep="Choose your subject and solve UGC-NET Paper 1 questions."),
    Course("cert_coding", "Full-stack development course / bootcamp", 3, 1, "Online courses",
           prep="Start CS50 or The Odin Project and push code to GitHub daily."),
    Course("cert_data", "Data science & AI certification", 3, 1, "Online / university certificate",
           prep="Learn Python, SQL and statistics; complete one Kaggle notebook."),
    Course("cert_cyber", "Cybersecurity certification (Security+ / CEH)", 3, 1, "Certification exam", "medium",
           prep="Start TryHackMe's Pre-Security path."),
    Course("cert_digital_marketing", "Digital marketing certification (Google, Meta, HubSpot)", 3, 0.5, "Online",
           prep="Complete Google Digital Garage and run a small social media page."),
    Course("cert_design", "UI/UX design course", 3, 1, "Online / design school", "medium",
           prep="Learn Figma and redesign three app screens."),
    Course("pg_design", "M.Des / PG Diploma in Design (NID, NIFT)", 3, 2, "NID DAT (PG) / NIFT PG entrance", "high", 1,
           "Build a portfolio of 10–15 pieces and solve NID/NIFT PG past papers."),
    Course("cert_art", "Illustration / digital art course + portfolio", 3, 0.5, "Portfolio", "medium",
           prep="Draw daily and post a portfolio of your best 15 pieces online."),
    Course("cert_animation", "Animation & VFX diploma", 3, 1, "Portfolio / interview", "medium",
           prep="Learn Blender (free) and finish a short animated scene."),
    Course("pg_journalism", "PG Diploma in Journalism (e.g. IIMC)", 3, 1, "IIMC / university entrance", "medium", 1,
           "Write one news story a week and follow current affairs daily."),
    Course("msw", "MSW (Master of Social Work)", 3, 2, "University entrance / merit",
           prep="Volunteer with an NGO and read about community development schemes."),
    Course("cert_hotel", "Hotel / culinary management diploma (e.g. IHM PG diploma)", 3, 1.5, "Merit / interview",
           "medium", prep="Cook regularly and volunteer at events or a restaurant."),
    Course("cert_fitness", "Fitness trainer certification", 3, 0.5, "ACE / ISSA / K11", "medium",
           prep="Train consistently and study basic anatomy."),
)

COURSES: dict[str, Course] = {c.id: c for c in _COURSES}

WILDCARDS: dict[str, Course] = {
    WILDCARD_INTER: Course(WILDCARD_INTER, "Intermediate (any group)", 1, 2,
                           prep="Pick the Intermediate group whose subjects you enjoy most: every group works here."),
    WILDCARD_DEGREE: Course(WILDCARD_DEGREE, "Any bachelor's degree", 2, 3,
                            prep="Choose a degree you enjoy; your marks and consistency matter more than the name."),
}


def resolve(step: str) -> Course:
    """Course for a route step, including wildcards and lateral-entry variants."""
    if step in WILDCARDS:
        return WILDCARDS[step]
    if step.endswith(LATERAL_SUFFIX):
        base = COURSES[step[: -len(LATERAL_SUFFIX)]]
        if base.level == 1:  # ITI -> diploma, 2nd year
            return Course(step, f"{base.name} (lateral entry, 2nd year)", 1, base.years - 1,
                          "ITI lateral entry (state polytechnic)", base.cost, 0,
                          "Revise your ITI trade theory and apply for lateral entry at a government polytechnic.")
        return Course(step, f"{base.name} (lateral entry, 2nd year)", base.level, base.years - 1,
                      "ECET / lateral entry exam", base.cost, 0,
                      "Solve ECET (lateral entry) papers: maths, physics, chemistry and your diploma branch subjects.")
    return COURSES[step]
