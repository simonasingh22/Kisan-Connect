PRODUCE_CATEGORY_GROUPS = (
    (
        'Vegetables',
        (
            'Tomato',
            'Potato',
            'Onion',
            'Cabbage',
            'Cauliflower',
            'Brinjal',
            'Green Chilli',
            'Capsicum',
            'Carrot',
            'Spinach',
            'Peas',
            'Cucumber',
            'Okra',
            'Pumpkin',
            'Garlic',
            'Ginger',
        ),
    ),
    (
        'Fruits',
        (
            'Mango',
            'Banana',
            'Apple',
            'Orange',
            'Grapes',
            'Papaya',
            'Guava',
            'Pomegranate',
            'Watermelon',
            'Muskmelon',
            'Lemon',
        ),
    ),
    (
        'Grains & Cereals',
        ('Wheat', 'Rice', 'Maize', 'Barley', 'Bajra', 'Jowar'),
    ),
    (
        'Pulses & Legumes',
        ('Chickpea', 'Lentils', 'Kidney Beans', 'Green Gram', 'Black Gram', 'Pigeon Pea'),
    ),
    (
        'Spices',
        ('Turmeric', 'Coriander', 'Cumin', 'Red Chilli', 'Black Pepper'),
    ),
    (
        'Oilseeds',
        ('Mustard', 'Groundnut', 'Soybean', 'Sunflower'),
    ),
    (
        'Other Produce',
        ('Sugarcane', 'Cotton', 'Fresh Flowers', 'Dairy Products'),
    ),
)

CATEGORY_ICONS = {
    'Vegetables': '🥬',
    'Fruits': '🍎',
    'Grains & Cereals': '🌾',
    'Pulses & Legumes': '🫘',
    'Spices': '🌶️',
    'Oilseeds': '🌻',
    'Other Produce': '🌱',
}

CATEGORY_GROUP_BY_NAME = {
    name.casefold(): group
    for group, names in PRODUCE_CATEGORY_GROUPS
    for name in names
}
