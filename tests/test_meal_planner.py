import pandas as pd
import re
import json
import sys
import logging
from typing import List
from pathlib import Path

from app.service import MealPlanner
from app.utils import generate_explanations, run_self_checks
from app.contants import REQUIRED_COLUMNS, NUMERIC_COLUMNS, STRING_COLUMNS

logging.basicConfig(
    level=logging.DEBUG,
    format='[%(asctime)s][%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FOOD_DB_PATH = PROJECT_ROOT / "app" / "food_db.csv"
PROFILES_PATH = PROJECT_ROOT / "tests" / "profiles.txt"


def load_food_db(filepath: str):
    """
    loads and validates the food items data from a CSV file.
    Ensures required columns exist and have valid types.
    """
    try:
        df = pd.read_csv(filepath)
    except FileNotFoundError:
        logger.error(f"The data file '{filepath}' was not found. Exiting.")
        return None

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        logger.error(f"CSV is missing required columns: {missing_columns}. Exiting.")
        return None

    
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df.dropna(subset=NUMERIC_COLUMNS, inplace=True)

    for col in STRING_COLUMNS:
        df[col] = df[col].fillna('').astype(str)
        if col != "name":
            df[col] = df[col].str.lower()

    df[NUMERIC_COLUMNS] = df[NUMERIC_COLUMNS].astype(int)
    df['is_scalable'] = df['is_scalable'].apply(lambda x: bool(int(x)) if str(x).isdigit() else (str(x).strip().lower() in ['true','t','yes','y']))

    df.sort_values(by=['name'], inplace=True, kind="mergesort")
    df.reset_index(drop=True, inplace=True)
    return df

def load_profiles_from_file(filepath: str) -> List[str]:
    """
    Reads user profiles from a text file, with one profile per line.
    
    Skips empty lines and lines that start with a '#' comment character.
    Returns an empty list if the file is not found.
    """
    profiles = []
    try:
        with open(filepath, 'r') as f:
            for line in f:
                stripped_line = line.strip()
                if stripped_line and not stripped_line.startswith('#'):
                    profiles.append(stripped_line)
        logger.info(f"Successfully loaded {len(profiles)} profiles from '{filepath}'.")
    except FileNotFoundError:
        logger.error(f"Profile file not found at '{filepath}'. Could not load any profiles.")
    
    return profiles

def parse_profile(text: str) -> dict:
    """
    Converts a free-text profile into a structured JSON-like dictionary
    """
    t = text.lower()
    profile = {
        "calorie_target": 2000,
        "exclude_allergens": [],
        "diet_constraints": [],
        "preferences": {}
    }

    #patterns like kcals, kcal, calories, kilocalories for 'calories' colmn
    m = re.search(r'(~?\s*)(\d{3,4})\s*(k?cals?|kilocalories?|calories?)', t)
    if m:
        profile["calorie_target"] = int(m.group(2))

    # patterns like "no X", "avoid X" for allergens
    for m in re.finditer(r'(?:no|avoid)\s+([a-z -]+?)(?:[,;.]|\s|$)', t):
        allergen = m.group(1).strip().replace('-', ' ')
        allergen = allergen.split()[0]
        profile["exclude_allergens"].append(allergen)
    profile["exclude_allergens"] = sorted(set([a.strip() for a in profile["exclude_allergens"] if a.strip()]))

    for diet in ['vegetarian', 'vegan']:
        if diet in t:
            profile["diet_constraints"].append(diet)

    # identifying the preferences by detecting high/low modifiers near nutrient words
    nutrients = ["protein","fiber","carbs","carb","fat","fats"]
    for n in nutrients:
        if re.search(r'(high|higher)\s+[^.]{0,20}\b' + re.escape(n) + r'\b', t):
            profile["preferences"][n if n != "carb" else "carbs"] = "high"
        if re.search(r'(low|lower)\s+[^.]{0,20}\b' + re.escape(n) + r'\b', t):
            profile["preferences"][n if n != "carb" else "carbs"] = "low"
    
    # Also handling patterns like "higher protein & fiber"
    if re.search(r'(high|higher)\s+[^.]*?(protein).*(fiber)|\b(fiber).*(protein)', t):
        profile["preferences"]["protein"] = "high"
        profile["preferences"]["fiber"] = "high"
    return profile


if __name__ == "__main__":
    food_db = load_food_db(FOOD_DB_PATH)
    if food_db is None:
        sys.exit(1)

    profile_texts = load_profiles_from_file(PROFILES_PATH)

    if not profile_texts:
        logger.warning("No profiles were loaded. Exiting.")
        sys.exit(1)

    for i, text in enumerate(profile_texts, start=1):
        logger.info(f"\n--- PROCESSING PROFILE {i}: '{text}' ---\n")
        structured_profile = parse_profile(text)
        meal_planner_obj = MealPlanner(structured_profile, food_db)
        meal_plan_result = meal_planner_obj.generate_meal_plan(structured_profile, food_db)
        explanations = generate_explanations(meal_plan_result['plan'], structured_profile)
        final_output = {
            "structured_profile_used": structured_profile,
            "day_summary": f"Generated a plan totaling {int(meal_plan_result['total_calories'])} kcal against a target of {structured_profile['calorie_target']} kcal.",
            "meals": explanations['meals']
        }
        logger.info(json.dumps(final_output, indent=2))
        try:
            run_self_checks(structured_profile, meal_plan_result, explanations)
        except AssertionError as e:
            logger.error(f"CHECK FAILED: {e}")