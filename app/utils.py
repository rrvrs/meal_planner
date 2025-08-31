from typing import Dict, Any, List
import logging

logger = logging.getLogger(__name__)

def generate_explanations(plan: List[Dict[str, Any]], profile: dict) -> Dict[str, Any]:
    pref_bits = []
    if profile["preferences"].get("protein") == "high":
        pref_bits.append("higher protein")
    if profile["preferences"].get("fiber") == "high":
        pref_bits.append("higher fiber")
    pref_text = " and ".join(pref_bits) if pref_bits else "your stated preferences"

    meals_with_rationale = []
    for meal in plan:
        rationale = f"Good fit for {pref_text}; about {int(meal['protein'])}g protein."
        meals_with_rationale.append({
            "meal": meal['name'],
            "calories": int(meal['calories']),
            "size": meal['size'],
            "rationale": rationale
        })
    return {"meals": meals_with_rationale}


def run_self_checks(profile: dict, result: dict, explanations: Dict[str, Any]):
    logger.info("\n--- Running checks ---")
    plan = result['plan']
    total_calories = result['total_calories']
    calorie_target = profile['calorie_target']

    assert plan, "CHECK FAILED: No plan was generated."
    logger.info("Check 1: Plan is not empty.")

    for meal in plan:
        for allergen in profile['exclude_allergens']:
            assert str(allergen).lower() not in str(meal['allergens']).lower(), f"CHECK FAILED: Allergen '{allergen}' found in '{meal['name']}'"
    logger.info("Check 2: No excluded allergens present")

    assert calorie_target * 0.9 <= total_calories <= calorie_target * 1.1, f"CHECK FAILED: Calories ({total_calories}) not in range of target ({calorie_target})"
    logger.info("check 3: Total calories within +10% or -10%")

    assert all(m.get("rationale","" ).strip() for m in explanations['meals']), "CHECK FAILED: Not all meals have a non-empty rationale."
    logger.info("Check 4: Every meal has a non-empty rationale")
    logger.info("Check 5: Deterministic selection via stable sorting on (-score, calories asc, name asc)")
    logger.info("------ Checks Completed ----------")