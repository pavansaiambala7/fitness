"""LangGraph coaching pipeline: metrics -> retrieval -> LLM advice -> grounding check.

Numbers (intensity, macro and hydration targets) are computed deterministically in Python;
the LLM only turns them, plus retrieved knowledge passages, into readable coaching advice.
"""

import json
import logging
import re
from typing import Any, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from app.config import settings
from app.database import SessionLocal
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)

ADVICE_TEXT_FIELDS = ("recommendation", "diet_guidance", "hydration_plan")
ADVICE_LIST_FIELDS = ("improvements", "suggestions", "safety_tips", "nutrition_tips")


class CoachingState(TypedDict, total=False):
    activity: dict[str, Any]
    user_profile: dict[str, Any]
    metrics: dict[str, Any]
    context: str
    advice: dict[str, Any]
    advice_source: str  # "llm" or "fallback"
    grounding_ok: bool


# --------------------------------------------------------------------------- nodes


def calculate_metrics(state: CoachingState) -> dict[str, Any]:
    activity = state["activity"]
    profile = state.get("user_profile") or {}
    duration = int(activity["duration_minutes"])
    calories = int(activity["calories_burned"])
    weight = profile.get("weight_kg")
    goal = profile.get("daily_calorie_goal")

    cpm = calories / duration if duration > 0 else 0.0
    if cpm < 5:
        intensity = "light"
    elif cpm < 8:
        intensity = "moderate"
    elif cpm < 12:
        intensity = "vigorous"
    else:
        intensity = "extreme"

    metrics: dict[str, Any] = {
        "activity_type": activity["activity_type"],
        "duration_minutes": duration,
        "calories_burned": calories,
        "calories_per_minute": round(cpm, 2),
        "intensity": intensity,
        "weight_kg": weight,
        # Weight-based targets need a real body weight; they stay None rather than being guessed.
        "protein_target_g": round(1.6 * weight) if weight else None,
        "carb_target_g": round(4 * weight) if weight else None,
        "hydration_ml": round(35 * weight + duration * 7) if weight else None,
        "exercise_fluid_ml": duration * 7,
        "fitness_goal": profile.get("fitness_goal"),
        "daily_calorie_goal": goal,
        # Share of the daily calorie-burn goal this one session covers.
        "calorie_goal_pct": round(100 * calories / goal) if goal else None,
    }
    return {"metrics": metrics}


def retrieve_passages(state: CoachingState) -> dict[str, Any]:
    with SessionLocal() as db:
        context = rag_service.retrieve_context(db, state["activity"]["activity_type"])
    return {"context": context}


def _build_prompt(state: CoachingState) -> tuple[str, str]:
    metrics = state["metrics"]
    profile = state.get("user_profile") or {}
    context = state.get("context") or "(no passages retrieved)"

    system = f"""You are an evidence-based fitness and sports-nutrition coach.
Write personalised post-workout coaching for one logged activity.

COMPUTED METRICS (authoritative; quote these exact numbers, never recompute or invent others):
{json.dumps(metrics, indent=2)}

ATHLETE PROFILE:
{json.dumps({k: profile.get(k) for k in ("age", "weight_kg", "height_cm", "daily_calorie_goal", "fitness_goal")}, indent=2)}

KNOWLEDGE BASE PASSAGES (ground your advice in these; do not contradict them):
{context}

Rules:
- If protein_target_g / hydration_ml are present, state them verbatim as numbers
  (e.g. "{metrics.get('protein_target_g')} g protein", "{metrics.get('hydration_ml')} ml water").
- If they are null, tell the athlete to add their body weight in the profile for personalised targets.
- If calorie_goal_pct is present, say how much of the daily calorie-burn goal this session covered.
- Tailor the advice to the athlete's fitness_goal when it is set.
- Be specific to the activity type and intensity. No medical diagnoses.

Respond with ONLY a JSON object, no markdown fences, with exactly these keys:
{{
  "recommendation": string (2-4 sentence overall assessment),
  "diet_guidance": string,
  "hydration_plan": string,
  "improvements": [string, ...],
  "suggestions": [string, ...],
  "safety_tips": [string, ...],
  "nutrition_tips": [string, ...]
}}"""
    human = (
        f"I just finished {metrics['duration_minutes']} minutes of "
        f"{metrics['activity_type'].replace('_', ' ').lower()} and burned {metrics['calories_burned']} kcal. "
        "What should I do next?"
    )
    return system, human


def _parse_advice(raw: str) -> dict[str, Any]:
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("LLM response contained no JSON object")
    data = json.loads(text[start : end + 1])

    advice: dict[str, Any] = {}
    for key in ADVICE_TEXT_FIELDS:
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"LLM response missing text field '{key}'")
        advice[key] = value.strip()
    for key in ADVICE_LIST_FIELDS:
        value = data.get(key)
        if not isinstance(value, list):
            raise ValueError(f"LLM response field '{key}' is not a list")
        advice[key] = [str(item).strip() for item in value if str(item).strip()]
    return advice


def _response_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):  # multi-part content blocks
        return "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content)


# Goal-specific additions for the deterministic fallback advice (keys match the profile's goals).
GOAL_ADVICE: dict[str, dict[str, str]] = {
    "WEIGHT_LOSS": {
        "summary": "For your weight-loss goal, consistency matters more than any single hard session.",
        "diet": "For weight loss, keep a modest calorie deficit but don't skip the post-workout protein.",
        "suggestion": "Add daily walking on top of planned workouts to raise total energy use without extra fatigue.",
        "nutrition": "Fill half your plate with vegetables to stay full on fewer calories.",
    },
    "MUSCLE_GAIN": {
        "summary": "For your muscle-gain goal, recovery and progressive overload drive results.",
        "diet": "For muscle gain, eat in a small calorie surplus and spread protein evenly across meals.",
        "suggestion": "Include 2-4 strength sessions a week that progressively add weight or reps.",
        "nutrition": "Have a protein-rich snack before bed to support overnight muscle repair.",
    },
    "ENDURANCE": {
        "summary": "For your endurance goal, build volume gradually and keep most sessions easy.",
        "diet": "For endurance, carbohydrates are your main fuel: don't under-eat them on training days.",
        "suggestion": "Keep about 80% of your weekly training at a conversational pace.",
        "nutrition": "For sessions over 60-90 minutes, take 30-60 g of carbohydrate per hour during exercise.",
    },
    "FLEXIBILITY": {
        "summary": "For your flexibility goal, short daily mobility work beats occasional long sessions.",
        "diet": "Balanced meals and good hydration help connective tissue recover between sessions.",
        "suggestion": "Add 10-15 minutes of stretching or yoga after workouts, when muscles are warm.",
        "nutrition": "Include foods rich in vitamin C and collagen-supporting protein to help tissue repair.",
    },
    "GENERAL_FITNESS": {
        "summary": "For general fitness, mixing cardio, strength and mobility gives the broadest benefits.",
        "diet": "Aim for balanced meals built around protein, vegetables and whole grains.",
        "suggestion": "Aim for 150 minutes of moderate activity a week plus two strength sessions.",
        "nutrition": "Keep processed snacks occasional and prioritise whole foods.",
    },
}


def _fallback_advice(metrics: dict[str, Any]) -> dict[str, Any]:
    """Deterministic advice derived only from the computed metrics."""
    activity = metrics["activity_type"].replace("_", " ").lower()
    intensity = metrics["intensity"]
    protein = metrics.get("protein_target_g")
    carbs = metrics.get("carb_target_g")
    hydration = metrics.get("hydration_ml")

    recommendation = (
        f"You completed {metrics['duration_minutes']} minutes of {activity}, burning "
        f"{metrics['calories_burned']} kcal ({metrics['calories_per_minute']} kcal/min), "
        f"which is {intensity} intensity."
    )
    if intensity in ("vigorous", "extreme"):
        recommendation += " Prioritise recovery today: refuel, rehydrate and keep tomorrow's session easy."
    else:
        recommendation += " This load is easy to recover from; you can train again tomorrow if you feel fresh."

    if protein and carbs:
        diet = (
            f"Aim for about {protein} g of protein and {carbs} g of carbohydrate across today, "
            "split over 3-5 meals. Have a meal or snack with 20-40 g protein and some carbohydrate "
            "within about two hours of finishing."
        )
    else:
        diet = (
            "Add your body weight to your profile to get personalised protein and carbohydrate targets. "
            "In the meantime, include 20-40 g of protein and a carbohydrate source in your next meal."
        )

    if hydration:
        hydration_plan = (
            f"Target roughly {hydration} ml of fluid today, including about {metrics['exercise_fluid_ml']} ml "
            "to cover this session. Sip steadily rather than all at once, and include sodium if you sweated heavily."
        )
    else:
        hydration_plan = (
            f"Replace about {metrics['exercise_fluid_ml']} ml of fluid for this session on top of your normal intake. "
            "Add your body weight to your profile for a full daily hydration target."
        )

    improvements = [
        "Log perceived effort or heart rate in additional metrics so intensity can be tracked more precisely.",
        "Progress gradually: increase duration or load by no more than about 10% per week.",
    ]
    if intensity == "light":
        improvements.append("Add short faster intervals or extra load to raise the training stimulus.")
    suggestions = [
        "Do 5-10 minutes of easy movement and light stretching to cool down.",
        "Plan at least one full rest or active-recovery day each week.",
    ]
    safety_tips = [
        "Stop and seek medical advice if you feel chest pain, dizziness or unusual shortness of breath.",
        "Warm up for 5-10 minutes before your next session.",
    ]
    if intensity == "extreme":
        safety_tips.append("Sessions this intense need 48 hours before another hard effort for the same muscles.")
    nutrition_tips = [
        "Choose whole-food protein sources such as eggs, dairy, fish, poultry, legumes or tofu.",
        "Pair carbohydrates with protein after training to restore glycogen and support repair.",
    ]

    goal_pct = metrics.get("calorie_goal_pct")
    if goal_pct is not None:
        recommendation += (
            f" This session covered {goal_pct}% of your daily goal of {metrics['daily_calorie_goal']} kcal burned."
        )

    goal_advice = GOAL_ADVICE.get(metrics.get("fitness_goal") or "")
    if goal_advice:
        recommendation += f" {goal_advice['summary']}"
        diet = f"{diet} {goal_advice['diet']}"
        suggestions.insert(0, goal_advice["suggestion"])
        nutrition_tips.insert(0, goal_advice["nutrition"])
    else:
        improvements.append("Set a fitness goal in your profile so your coaching can be tailored to it.")

    return {
        "recommendation": recommendation,
        "diet_guidance": diet,
        "hydration_plan": hydration_plan,
        "improvements": improvements,
        "suggestions": suggestions,
        "safety_tips": safety_tips,
        "nutrition_tips": nutrition_tips,
    }


def generate_advice(state: CoachingState) -> dict[str, Any]:
    metrics = state["metrics"]
    if not settings.gemini_api_key:
        logger.warning("FITNESS_GEMINI_API_KEY is not set; using deterministic fallback advice")
        return {"advice": _fallback_advice(metrics), "advice_source": "fallback"}

    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_google_genai import ChatGoogleGenerativeAI

        llm = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.gemini_api_key,
            temperature=0.4,
            max_retries=2,
            timeout=60,
        )
        system, human = _build_prompt(state)
        response = llm.invoke([SystemMessage(content=system), HumanMessage(content=human)])
        advice = _parse_advice(_response_text(response.content))
        return {"advice": advice, "advice_source": "llm"}
    except Exception as exc:  # any LLM/parse failure -> deterministic advice
        logger.warning("LLM advice generation failed (%s: %s); using fallback", type(exc).__name__, exc)
        return {"advice": _fallback_advice(metrics), "advice_source": "fallback"}


def _number_variants(value: int) -> set[str]:
    return {str(value), f"{value:,}"}


def check_grounding(state: CoachingState) -> dict[str, Any]:
    """Verify the advice quotes the computed protein and hydration targets.

    If a target is missing from the text, the authoritative number is appended to the
    relevant field so the user always sees the computed value.
    """
    metrics = state["metrics"]
    advice = dict(state["advice"])
    full_text = " ".join(
        [advice.get(k, "") for k in ADVICE_TEXT_FIELDS]
        + [item for k in ADVICE_LIST_FIELDS for item in advice.get(k, [])]
    )

    grounding_ok = True
    protein: Optional[int] = metrics.get("protein_target_g")
    if protein is not None and not any(v in full_text for v in _number_variants(protein)):
        grounding_ok = False
        advice["diet_guidance"] = f"{advice['diet_guidance']} Daily protein target: {protein} g."
    hydration: Optional[int] = metrics.get("hydration_ml")
    if hydration is not None and not any(v in full_text for v in _number_variants(hydration)):
        grounding_ok = False
        advice["hydration_plan"] = f"{advice['hydration_plan']} Daily fluid target: {hydration} ml."

    if not grounding_ok:
        logger.info("Advice was not grounded in computed metrics; appended authoritative targets")
    return {"advice": advice, "grounding_ok": grounding_ok}


# --------------------------------------------------------------------------- graph

_compiled_graph = None


def build_coaching_graph():
    graph = StateGraph(CoachingState)
    graph.add_node("calculate_metrics", calculate_metrics)
    graph.add_node("retrieve_passages", retrieve_passages)
    graph.add_node("generate_advice", generate_advice)
    graph.add_node("check_grounding", check_grounding)
    graph.add_edge(START, "calculate_metrics")
    graph.add_edge("calculate_metrics", "retrieve_passages")
    graph.add_edge("retrieve_passages", "generate_advice")
    graph.add_edge("generate_advice", "check_grounding")
    graph.add_edge("check_grounding", END)
    return graph.compile()


def get_coaching_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_coaching_graph()
    return _compiled_graph
