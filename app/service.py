import re
import itertools
import pandas as pd
from typing import Dict, Any, List
import logging

logger = logging.getLogger(__name__)


class MealPlanner():
    food_df = None
    user_profile = None

    def __init__(self, user_profile: dict, food_df: pd.DataFrame):
        self.food_df = food_df
        self.user_profile = user_profile


    @staticmethod
    def _score_meal(meal: Dict[str, Any], preferences: Dict[str, str]) -> float:
        """
        Calculates a score for a meal by rewarding it based on user preferences
        """
        score = 0.0
        if preferences.get("protein") == "high":
            score += 1.5 * float(meal['protein'])
        if preferences.get("fat") == "low" or preferences.get("fats") == "low" or preferences.get("carbs") == "low":
            score += max(0.0, 1000.0 / (1.0 + float(meal['calories'])))
        return score
    

    @staticmethod
    def _get_current_calories(plan: List[Dict[str, Any]]):
        return sum(m['calories'] for m in plan)


    def _filter_foods_by_constraints(self, food_df: pd.DataFrame, profile: dict) -> pd.DataFrame:
        plan_df = food_df.copy() # generating this for each profile to prevent overlaps
        for diet in profile['diet_constraints']:
            plan_df = plan_df[plan_df['tags'].str.contains(diet, case=False, na=False)]
        for allergen in profile['exclude_allergens']:
            plan_df = plan_df[~plan_df['allergens'].str.contains(allergen, case=False, na=False, regex=False)]
        return plan_df


    def _get_meal_candidates(self, meal_type: str, available_foods: pd.DataFrame, top_n: int = 8) -> List[Dict]:
        return available_foods[available_foods['meal_type'].str.contains(meal_type, case=False, na=False)].head(top_n).to_dict('records')
    

    def _create_base_plan(self, available_foods: pd.DataFrame):
        breakfasts = self._get_meal_candidates('breakfast', available_foods)
        lunches = self._get_meal_candidates('lunch', available_foods)
        dinners = self._get_meal_candidates('dinner', available_foods)

        if not all([breakfasts, lunches, dinners]):
            return {"plan": [], "total_calories": 0, "note": "Missing at least one meal category after filtering."}

        best_plan = None
        best_plan_rating = None

        for combo in itertools.product(breakfasts, lunches, dinners):
            if len({meal['name'] for meal in combo}) != 3:
                continue
            combo_calories = sum(meal['calories'] for meal in combo)
            combo_score = sum(meal['score'] for meal in combo)
            calorie_difference = abs(combo_calories - self.user_profile['calorie_target'])

            current_plan_rating = (calorie_difference, -combo_score, combo_calories)

            if best_plan_rating is None or current_plan_rating < best_plan_rating:
                best_plan_rating = current_plan_rating
                best_plan = [meal.copy() for meal in combo]

        if not best_plan:
            return {"plan": [], "total_calories": 0, "note": "Could not assemble a valid 3-meal combo."}

        return {"plan": best_plan}
    

    def _attempt_to_scale_meal(self, meal: Dict[str, Any], delta_units: int) -> bool:
        """
        tries to increase or decrease the quantity of a scalable flagged meal
        returns True if successful otherwise False
        """
        if not meal.get('is_scalable', False):
            return False

        base_calories = int(meal['base_calories'])
        base_protein = int(meal['base_protein'])

        if delta_units > 0 and base_calories <= 0:
            logger.debug(f"Prevented scaling of '{meal['name']}' because its base_calories is zero.")
            return False #Prevent scaling if it adds zero calories, avoiding infinite loops -> edge case
        
        # determining the current quantity from the 'size' string or base data
        size_match = re.match(r'^\s*(\d+)\s+([a-zA-Z]+)s?$', str(meal['size']).strip().lower())
        current_quantity = int(size_match.group(1)) if size_match else int(meal['base_quantity'])
        unit_name = size_match.group(2) if size_match else meal['base_unit_name']
        
        new_quantity = current_quantity + delta_units

        # checikng against quantity limits (must be at least 1 OR not more than max)
        if new_quantity < 1 or new_quantity > int(meal['max_daily_servings']):
            return False

        meal['calories'] += delta_units * base_calories
        meal['protein'] += delta_units * base_protein
        meal['size'] = f"{new_quantity} {unit_name}" + ("s" if new_quantity != 1 and not unit_name.endswith("s") else "")
        return True
    

    def _increase_calories_in_plan(self, plan: List[Dict[str, Any]], available_foods: pd.DataFrame) -> None:
        """Adds calories to a plan that is below the target range."""
        upper_bound = int(1.1 * self.user_profile['calorie_target'])
        lower_bound = int(0.9 * self.user_profile['calorie_target'])
        
        # trying to introduce variety by adding snacks
        plan_names = {meal['name'] for meal in plan}
        snack_candidates = available_foods[available_foods['meal_type'].str.contains('snack', case=False, na=False)]
        
        for _, candidate in snack_candidates.iterrows():
            if candidate['name'] not in plan_names:
                if self._get_current_calories(plan) + int(candidate['calories']) <= upper_bound:
                    plan.append(candidate.to_dict())
                    break
        
        # If it is still low, scale up an existing item
        if self._get_current_calories(plan) < lower_bound:
            scalable_meals = sorted([m for m in plan if m.get('is_scalable', False)], key=lambda r: (r.get('base_protein', 0) / max(1, r.get('base_calories', 1))), reverse=True)
            for meal_to_scale in scalable_meals:
                while self._get_current_calories(plan) < lower_bound and self._attempt_to_scale_meal(meal_to_scale, +1):
                    pass # Continue scaling until the lower bound is met


    def _reduce_calories_in_plan(self, plan: List[Dict[str, Any]], available_foods: pd.DataFrame) -> None:
        """
        Reduces calories in a plan that is above the target range
        """
        target = self.user_profile['calorie_target']
        upper_bound = int(1.1 * target)

        # trying to scale down an existing item
        for meal in sorted(plan, key=lambda x: x['calories'], reverse=True):
            if self._attempt_to_scale_meal(meal, -1):
                break
        
        # If it is still high, swap a high-calorie item for a lower-calorie one
        if self._get_current_calories(plan) > upper_bound:
            for meal_to_replace in sorted(plan, key=lambda x: x['calories'], reverse=True):
                primary_meal_type = str(meal_to_replace['meal_type']).split(",")[0]
                
                # trying to find other foods of the same type that are not already in the plan
                replacement_options = available_foods[
                    (available_foods['meal_type'].str.contains(primary_meal_type, case=False, na=False)) & 
                    (available_foods['name'] != meal_to_replace['name'])
                ]
                
                candidates = []
                for _, candidate_row in replacement_options.iterrows():
                    new_total = self._get_current_calories(plan) - meal_to_replace['calories'] + int(candidate_row['calories'])
                    if new_total <= upper_bound:
                        calorie_difference = abs(new_total - target)
                        candidates.append((calorie_difference, int(candidate_row['calories']), candidate_row))
                
                if candidates:
                    # finding the best replacement (closest to target, then lowest calories)
                    candidates.sort(key=lambda x: (x[0], x[1]))
                    best_replacement = candidates[0][2].to_dict()
                    
                    #  swapping them in the plan
                    for i, plan_meal in enumerate(plan):
                        if plan_meal['name'] == meal_to_replace['name']:
                            plan[i] = best_replacement
                            return
                        

    def _refine_and_balance_plan(self, plan: List[Dict[str, Any]], available_foods: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Adjusts a generated meal plan to better fit the calorie target by
        adding, scaling, or swapping meals.
        """
        if not plan:
            return []

        target = self.user_profile['calorie_target']
        lower_bound, upper_bound = int(0.9 * target), int(1.1 * target)
        
        current_calories = self._get_current_calories(plan)

        if current_calories > upper_bound:
            self._reduce_calories_in_plan(plan, available_foods)
        elif current_calories < lower_bound:
            self._increase_calories_in_plan(plan, available_foods)
            
        return plan


    def generate_meal_plan(self, user_profile: dict, food_df: pd.DataFrame) -> Dict[str, Any]:
        plan_df = self._filter_foods_by_constraints(food_df, user_profile)
        if plan_df.empty:
            return {"plan": [], "total_calories": 0, "note": "No items left after applying diet/allergen filters."}

        plan_df = plan_df.copy()
        plan_df['score'] = plan_df.apply(lambda row: self._score_meal(row, user_profile['preferences']), axis=1)
        plan_df.sort_values(by=['score','calories','name'], ascending=[False, True, True], inplace=True, kind="mergesort")


        base_plan_result = self._create_base_plan(plan_df)
        if not base_plan_result.get("plan"):
            return {**base_plan_result, "total_calories": 0}

        refined_plan = self._refine_and_balance_plan(base_plan_result["plan"], plan_df)

        final_calories = self._get_current_calories(refined_plan)
        return {"plan": refined_plan, "total_calories": final_calories}