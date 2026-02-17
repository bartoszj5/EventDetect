"""Object category mapping used by the AI processor."""

OBJECT_CATEGORIES = {
    "people": {
        "display_name": "👤 People",
        "classes": ["person"],
    },
    "vehicles": {
        "display_name": "🚗 Vehicles",
        "classes": ["car", "motorcycle", "bus", "truck", "bicycle", "train", "boat"],
    },
    "animals": {
        "display_name": "🐾 Animals",
        "classes": ["dog", "cat", "bird", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe"],
    },
    "other": {
        "display_name": "📦 Other objects",
        "classes": [
            "backpack",
            "umbrella",
            "handbag",
            "tie",
            "suitcase",
            "frisbee",
            "skis",
            "snowboard",
            "sports ball",
            "kite",
            "baseball bat",
            "baseball glove",
            "skateboard",
            "surfboard",
            "tennis racket",
            "bottle",
            "wine glass",
            "cup",
            "fork",
            "knife",
            "spoon",
            "bowl",
            "banana",
            "apple",
            "sandwich",
            "orange",
            "broccoli",
            "carrot",
            "hot dog",
            "pizza",
            "donut",
            "cake",
            "chair",
            "couch",
            "potted plant",
            "bed",
            "dining table",
            "toilet",
            "tv",
            "laptop",
            "mouse",
            "remote",
            "keyboard",
            "cell phone",
            "microwave",
            "oven",
            "toaster",
            "sink",
            "refrigerator",
            "book",
            "clock",
            "vase",
            "scissors",
            "teddy bear",
            "hair drier",
            "toothbrush",
            "stop sign",
            "parking meter",
            "bench",
        ],
    },
}

CATEGORY_ALIASES = {
    "people": "people",
    "person": "people",
    "vehicles": "vehicles",
    "vehicle": "vehicles",
    "animals": "animals",
    "animal": "animals",
    "other": "other",
}


def normalize_category(category: str) -> str:
    """Normalize category aliases to canonical keys."""
    normalized = (category or "").strip().lower()
    return CATEGORY_ALIASES.get(normalized, normalized)


def get_category_for_class(class_name: str) -> str:
    """Return category key for a given YOLO class name."""
    normalized = class_name.lower()
    for category, data in OBJECT_CATEGORIES.items():
        if normalized in [cls.lower() for cls in data["classes"]]:
            return category
    return "other"


def get_classes_for_category(category: str) -> list:
    """Return class names for a category key."""
    canonical = normalize_category(category)
    return OBJECT_CATEGORIES.get(canonical, {}).get("classes", [])


def get_category_display_name(category: str) -> str:
    """Return display label for a category key."""
    canonical = normalize_category(category)
    return OBJECT_CATEGORIES.get(canonical, {}).get("display_name", category)


def get_all_categories() -> dict:
    """Return all category definitions."""
    return OBJECT_CATEGORIES
