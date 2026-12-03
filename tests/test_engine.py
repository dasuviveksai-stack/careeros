"""Engine pipeline: reachability (pathways), fit and goals (scoring), explanations, and the assembled plan."""
import pytest

from app import engine, explain, pathways, scoring
from app.careers import CAREERS_BY_ID
from app.profile import parse_profile


def P(**kw):  # noqa: N802 - short helper for readable profiles
    return parse_profile({"level": "class10", **kw})


def ids(result):
    return [m["id"] for m in result["matches"]]


# --- reachability: routes open from where the student is --------------------------------------------
def test_class10_route_starts_with_recommended_group():
    path = pathways.paths_for(P(), CAREERS_BY_ID["doctor"])[0]
    assert path.steps == ("inter_bipc", "mbbs") and path.years == 7.5


def test_class10_any_group_route_picks_group_by_strongest_subjects():
    strong_social = P(skills={"social": 5, "english": 5, "maths": 1, "biology": 1, "accounts": 1})
    assert pathways.paths_for(strong_social, CAREERS_BY_ID["journalist"])[0].steps[0] == "inter_hec"
    assert pathways.best_group(P(skills={"maths": 5, "physics": 5})) == "inter_mpc"


def test_intermediate_group_closes_routes_needing_another_group():
    mec = parse_profile({"level": "intermediate", "group": "inter_mec"})
    assert pathways.paths_for(mec, CAREERS_BY_ID["doctor"]) == []
    assert pathways.paths_for(mec, CAREERS_BY_ID["chartered_accountant"])[0].continues


def test_studying_adds_time_to_finish_current_course():
    studying = parse_profile({"level": "intermediate", "group": "inter_bipc", "status": "studying"})
    done = parse_profile({"level": "intermediate", "group": "inter_bipc", "status": "completed"})
    doctor = CAREERS_BY_ID["doctor"]
    assert pathways.paths_for(studying, doctor)[0].years == pathways.paths_for(done, doctor)[0].years + 1


def test_diploma_lateral_entry_into_btech():
    path = pathways.paths_for(parse_profile({"level": "diploma", "branch": "dip_ece"}),
                            CAREERS_BY_ID["electronics_engineer"])[0]
    assert path.steps == ("btech_ece@lateral",) and path.years == 3 and path.continues


def test_iti_can_go_to_diploma_or_open_schooling():
    iti = parse_profile({"level": "iti", "trade": "iti_mechanic"})
    assert pathways.paths_for(iti, CAREERS_BY_ID["mechanical_engineer"])[0].steps[0] == "dip_mech@lateral"
    assert pathways.paths_for(iti, CAREERS_BY_ID["hotel_manager"])[0].steps[0] == "nios_12"
    assert pathways.paths_for(iti, CAREERS_BY_ID["technician"])[0].steps == ()


def test_graduate_uses_own_degree_or_any_degree_routes():
    bcom = parse_profile({"level": "degree", "degree": "bcom"})
    assert pathways.paths_for(bcom, CAREERS_BY_ID["financial_analyst"])[0].steps == ("mba",)
    assert pathways.paths_for(bcom, CAREERS_BY_ID["doctor"]) == []
    btech = parse_profile({"level": "working", "degree": "btech_cse"})
    assert pathways.paths_for(btech, CAREERS_BY_ID["software_developer"])[0].steps == ()


# --- fit components -------------------------------------------------------------------------------------
def test_activity_fit_uses_holland_codes():
    helper = P(activities=["helping"])
    assert scoring.activity_fit(helper, CAREERS_BY_ID["social_worker"]) > scoring.activity_fit(
        helper, CAREERS_BY_ID["chartered_accountant"])
    assert scoring.activity_fit(P(), CAREERS_BY_ID["nurse"]) == 0.0
    assert scoring.riasec_code(("helping", "drawing", "writing")).startswith("A")


def test_domain_fit_rewards_primary_and_coverage():
    p = P(domains=["design", "tech"])
    assert scoring.domain_fit(p, CAREERS_BY_ID["ux_designer"]) == 1.0
    assert scoring.domain_fit(p, CAREERS_BY_ID["architect"]) < 1.0
    assert scoring.domain_fit(p, CAREERS_BY_ID["data_scientist"]) == pytest.approx(0.925)  # tech yes, science no
    assert scoring.domain_fit(P(domains=["engineering"]), CAREERS_BY_ID["architect"]) == scoring.SECONDARY_DOMAIN_FIT
    assert scoring.domain_fit(p, CAREERS_BY_ID["lawyer"]) == 0.0


def test_skill_fit_drops_with_gap_size():
    doctor = CAREERS_BY_ID["doctor"]
    assert scoring.skill_fit(P(skills={"biology": 5, "chemistry": 4, "empathy": 4}), doctor) == 1.0
    assert scoring.skill_fit(P(skills={"biology": 1, "chemistry": 4, "empathy": 4}), doctor) == pytest.approx(2 / 3)


def test_environment_fit_is_share_of_preferred_settings():
    p = P(environments=["studio", "remote"])
    assert scoring.environment_fit(p, CAREERS_BY_ID["ux_designer"]) == 1.0
    assert scoring.environment_fit(p, CAREERS_BY_ID["architect"]) == 0.5


def test_value_fit_for_early_earning_prefers_short_routes():
    p = P(priorities=["early_earning"])
    short = pathways.paths_for(p, CAREERS_BY_ID["technician"])[0]
    long_ = pathways.paths_for(p, CAREERS_BY_ID["doctor"])[0]
    technician, doctor = CAREERS_BY_ID["technician"], CAREERS_BY_ID["doctor"]
    assert scoring.value_fit(p, technician, short) > scoring.value_fit(p, doctor, long_)


# --- constraints --------------------------------------------------------------------------------------
def test_constraints_lower_scores_and_add_caveats():
    base = {"domains": ["health"], "activities": ["helping"], "skills": {"biology": 5, "chemistry": 4, "empathy": 4}}
    easy = scoring.score_career(P(**base), CAREERS_BY_ID["doctor"])
    hard = scoring.score_career(P(**base, study_years="short", budget="low", marks="below_60"), CAREERS_BY_ID["doctor"])
    assert hard.score < easy.score
    text = " ".join(explain.caveats(P(**base, study_years="short", budget="low", marks="below_60"), hard))
    assert "years of study" in text and "expensive" in text and "serious preparation" in text


def test_scores_bounded_and_sorted(tech_profile):
    ranked = scoring.rank(parse_profile(tech_profile))
    scores = [m.score for m in ranked]
    assert scores == sorted(scores, reverse=True) and all(0 <= s <= 1 for s in scores)


# --- goals ---------------------------------------------------------------------------------------------
def test_goal_mentions_prefers_longest_keyword_and_whole_words():
    assert scoring.goal_mentions("help with sports injury recovery") == ["physiotherapist"]
    assert scoring.goal_mentions("I can do anything") == []          # "ca" must be a whole word
    assert scoring.goal_mentions("become a CA or a lawyer") == ["chartered_accountant", "lawyer"]
    assert scoring.goal_mentions("hotel management") == ["hotel_manager"]


def test_named_goal_leads_when_it_fits(bipc_profile):
    result = engine.assess(parse_profile(bipc_profile))
    top = result["matches"][0]
    assert top["id"] == "doctor" and top["named_in_goal"]
    assert "named this in your goal" in top["reasons"][0]


def test_poorly_fitting_goal_is_shown_but_not_first():
    p = P(domains=["design"], activities=["drawing"], skills={"drawing": 5, "creativity": 5, "fitness": 1},
          goal="defence")
    result = engine.assess(p)
    assert "defence_officer" in ids(result) and ids(result)[0] != "defence_officer"


def test_unreachable_goal_is_explained_honestly():
    result = engine.assess(parse_profile({"level": "degree", "degree": "bcom", "domains": ["health"],
                                          "activities": ["helping"], "goal": "doctor"}))
    note = result["goal_check"][0]
    assert note["id"] == "doctor" and "Intermediate BiPC" in note["message"]
    assert "doctor" not in ids(result) and note["alternatives"]


# --- output ---------------------------------------------------------------------------------------------
def test_plan_runs_from_today_to_first_job(bipc_profile):
    plan = engine.assess(parse_profile(bipc_profile))["matches"][0]["plan"]
    kinds = [s["kind"] for s in plan["steps"]]
    assert kinds[0] == "prepare" and kinds[-1] == "job" and "course" in kinds
    assert plan["exams"] == ["NEET-UG"] and plan["route_ids"] == ["mbbs"] and plan["try_it"]


def test_studying_student_plan_starts_with_finishing():
    p = parse_profile({"level": "diploma", "branch": "dip_civil", "status": "studying", "domains": ["engineering"]})
    assert engine.assess(p)["matches"][0]["plan"]["steps"][0]["kind"] == "finish"


def test_next_options_group_careers_by_next_course():
    result = engine.assess(P(domains=["health", "commerce"], activities=["helping", "organising"]))
    names = [o["id"] for o in result["next_options"]]
    assert set(names) <= {"inter_mpc", "inter_bipc", "inter_mec", "inter_cec", "inter_hec", "dip_cse", "dip_ece",
                          "dip_eee", "dip_mech", "dip_civil", "dip_auto", "iti_electrician", "iti_mechanic"}
    assert all(o["leads_to"] for o in result["next_options"])


def test_by_field_differentiates_every_chosen_field():
    result = engine.assess(P(domains=["agri", "law_gov", "media"], activities=["writing"]))
    fields = {f["domain"]: [c["id"] for c in f["careers"]] for f in result["by_field"]}
    assert set(fields) == {"agri", "law_gov", "media"}
    assert all(fields.values())


def test_by_field_without_chosen_fields_uses_strongest():
    result = engine.assess(P(activities=["fixing"]))
    assert len(result["by_field"]) == scoring.TOP_N


def test_every_match_is_explained(tech_profile):
    for match in engine.assess(parse_profile(tech_profile))["matches"]:
        assert len(match["reasons"]) >= 2
        assert match["factors"] and 0 <= match["score"] <= 100


def test_empty_profile_asks_follow_up_questions():
    result = engine.assess(P())
    assert result["status"] == "needs_more_info" and result["matches"] == []
    assert len(result["follow_up_questions"]) >= 2


def test_goal_alone_is_enough():
    assert engine.assess(P(goal="I want to be a pilot"))["status"] == "ok"


def test_profile_summary_describes_student(tech_profile):
    summary = engine.assess(parse_profile(tech_profile))["profile_summary"]
    assert "MPC" in summary["stage"] and "(studying)" in summary["stage"]
    assert summary["personality_code"].startswith("I")
    assert summary["fields"] == ["Technology & IT", "Core engineering"]


def test_suggested_questions_reference_top_match(tech_profile):
    result = engine.assess(parse_profile(tech_profile))
    assert result["matches"][0]["title"] in result["suggested_questions"][0]
    assert engine.suggested_questions([]) == []


# --- what-if -------------------------------------------------------------------------------------------
def test_what_if_reports_changes_and_insight(bipc_profile):
    base = parse_profile(bipc_profile)
    scenario = parse_profile({**bipc_profile, "study_years": "short", "budget": "low"})
    result = engine.what_if(base, scenario)
    assert {c["field"] for c in result["changes"]} == {"study_years", "budget"}
    doctor = next(r for r in result["rows"] if r["id"] == "doctor")
    assert doctor["score_after"] < doctor["score_before"]
    assert result["insight"]


def test_what_if_without_changes_keeps_top(tech_profile):
    p = parse_profile(tech_profile)
    result = engine.what_if(p, p)
    assert result["changes"] == [] and "stays your best fit" in result["insight"]
