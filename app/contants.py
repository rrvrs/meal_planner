RAW_PROFILE_TEXTS = [
    "38f, vegetarian, avoid peanuts; weight loss ~1600 kcal; prefers higher protein & fiber.",
    "Vegan, ~2000 kcal, high protein, no soy",
    "Vegetarian, ~1400 kcal, no dairy, no eggs, no soy, high protein"
]

REQUIRED_COLUMNS = [
    'name', 'calories', 'protein', 'size', 'meal_type', 'tags', 'allergens',
    'is_scalable', 'base_calories', 'base_protein', 'base_unit_name',
    'base_quantity', 'max_daily_servings'
]

NUMERIC_COLUMNS = ['calories', 'protein', 'base_calories', 'base_protein', 'base_quantity', 'max_daily_servings']

STRING_COLUMNS = ['allergens', 'tags', 'meal_type', 'size', 'base_unit_name', 'name']