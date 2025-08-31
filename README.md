# Meal Planner Challenge

It is a smart, deterministic meal planner that converts a user's free-text dietary goals into a structured, single-day meal plan.

### Problem Framing

* **Goal**=> To translate ambiguous user requests (e.g., "38f, vegetarian, ~1600 kcal, high protein") into a concrete, safe, and explainable meal plan.
* **Priorities**=> The system prioritizes respecting non-negotiable constraints like allergies and diet type, while optimizing for user preferences (like high protein) and calorie targets.
* **Key Feature**=> The planner is designed to be robust, handling difficult or "impossible" profiles gracefully by finding the best possible compromise and clearly explaining its choices.

### How to Run

1.  Ensure you have Python 3 and the requirements installed (`pip install -r requirements.txt`).
2.  Run the project from your terminal:
    ```sh
    cd app
    python3 main.py
    ```
3.  Run tests
    ```sh
    python3 -m tests.test_meal_planner
    ```

### Data Model (food_db.csv)

The food database is a CSV file with the following columns:

* **name**: The display name of the food item.
* **calories**: Total calories for the default serving size.
* **allergens**: Comma-separated list of allergens (e.g., "dairy,nuts").
* **protein**: Protein in grams.
* **size**: A human-readable serving size (e.g., "1 bowl", "2 eggs").
* **meal_type**: The meal category (e.g., "breakfast", "snack").
* **tags**: Diet compatibility tags (e.g., "vegetarian,vegan").
* **is_scalable**: (True/False) Whether the quantity of this item can be adjusted.
* **base_calories**: Calories per single unit for scalable items.
* **base_protein**: Protein per single unit for scalable items.
* **base_unit_name**: The name of a single unit (e.g., "egg", "roti").
* **base_quantity**: The number of units in the default serving.
* **max_daily_servings**: A sensible limit on the number of units/servings per day.

### Profile Schema (JSON Output)

The free-text input is parsed into this structured JSON format:

```json
{
  "calorie_target": 1600,
  "exclude_allergens": ["peanuts"],
  "diet_constraints": ["vegetarian"],
  "preferences": {
    "protein": "high",
    "fiber": "high"
  }
}
```