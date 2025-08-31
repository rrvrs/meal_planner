# Scoring Design

The meal scoring system translates user preferences into a numerical score to rank food items. It is a simple, weighted model:

    Base Score: Every meal starts with a score of 0.

    High Protein Bonus: If the user profile requests "high protein," a meal is rewarded based on its protein content. The formula score += 1.5 * protein_grams gives a significant advantage to protein-rich foods.

    Low Fat/Carb Bonus: If "low fat" or "low carb" is requested, the system rewards less calorie-dense foods as a proxy. The formula score += 1000 / (1 + calories) provides an inverse bonus, giving more points to lighter meals.

This score is then used as the primary sorting key to find the best combination of meals that also meets the calorie target.

# Fallback & Edge-Case Strategy

The planner is designed to be resilient and fail gracefully. It has a multi-layered strategy for handling difficult profiles:

- If a user's diet and allergen constraints are so strict that no food items remain, the planner stops and returns a note explaining this.

- If foods are available but not in the right categories (e.g., no breakfasts), the planner returns a note that a valid 3-meal plan could not be formed.

- This is the **core** fallback. If the best rated plan is outside the calorie target:

        If too low: It first tries to add a new food (prioritizing snacks for variety). If that's not enough, it attempts to scale up an existing meal's quantity, respecting the max_daily_servings limit from the data.

        If too high: It first tries to scale down a meal's quantity. If that fails, it will attempt to swap the highest-calorie meal for a lighter alternative of the same type (e.g., a different lunch).

- Finally, after all refinements, the plan still fails a check (like the calorie window), the try...except block ensures the program prints the "best-effort" plan and then clearly states which check failed, explaining the final compromise.

# What to Improve Next

- The data could be expanded to include a list of ingredients for each meal. This would allow the system to generate a consolidated shopping list for the day's plan—the "Shopping view" twist.

- The current planner solves for a single day. A major improvement would be to plan for 3 or 7 days, with a scoring penalty for repeating meals too soon to ensure greater variety.

- Implement the "Substitution" twist. After a plan is generated, allow the user to provide a follow-up command like "swap lunch for something with lower carbs," and have the planner re-calculate only that part of the plan.