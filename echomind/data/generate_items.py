"""One-time script to generate 18 Perseus item stubs under perseus_items/."""

# ruff: noqa: E501
from __future__ import annotations

import json
from pathlib import Path

ITEMS_DIR = Path(__file__).resolve().parent / "perseus_items"
ITEMS_DIR.mkdir(exist_ok=True)

BASE_ITEM = {
    "itemDataVersion": {"major": 0, "minor": 1},
    "hints": [],
    "answer": None,
    "answerArea": {
        "calculator": False,
        "chi2Table": False,
        "periodicTable": False,
        "tTable": False,
        "zTable": False,
        "statistics": False,
        "normalDist": False,
    },
}


def image_radio_item(
    item_id: str,
    choices: list[dict],
    prompt: str = "",
    multiple_select: bool = False,
) -> dict:
    widget_id = f"{item_id}_widget"
    image_widgets = {}
    for c in choices:
        img_id = c["image_id"]
        image_widgets[img_id] = {
            "type": "image",
            "alignment": "block",
            "options": {
                "alt": c.get("alt", ""),
                "title": "",
                "caption": "",
                "url": c.get("url", "https://placehold.co/200x200?text=%F0%9F%90%B6"),
                "backgroundImage": True,
            },
            "version": {"major": 0, "minor": 0},
        }
    content = (
        prompt + f"\n\n[[\u2603 {widget_id} 1]]"
        if prompt
        else f"[[\u2603 {widget_id} 1]]"
    )
    item = {
        "question": {
            "content": content,
            "images": {},
            "widgets": {
                widget_id: {
                    "type": "image-radio",
                    "alignment": "default",
                    "static": False,
                    "graded": True,
                    "options": {
                        "choices": [
                            {
                                "content": f"[[\u2603 {c['image_id']} 1]]",
                                "correct": c.get("correct", False),
                                "noneOfTheAbove": False,
                            }
                            for c in choices
                        ],
                        "display": "block",
                        "multipleSelect": multiple_select,
                        "onePerLine": True,
                        "hasNoneOfTheAbove": False,
                        "count": len(choices),
                    },
                    "version": {"major": 0, "minor": 0},
                },
                **image_widgets,
            },
        },
        **BASE_ITEM,
    }
    return item


def sorter_item(
    item_id: str,
    correct_order: list[str],
    prompt: str = "",
    layout: str = "horizontal",
) -> dict:
    widget_id = f"{item_id}_widget"
    content = (
        prompt + f"\n\n[[\u2603 {widget_id} 1]]"
        if prompt
        else f"[[\u2603 {widget_id} 1]]"
    )
    item = {
        "question": {
            "content": content,
            "images": {},
            "widgets": {
                widget_id: {
                    "type": "sorter",
                    "alignment": "default",
                    "static": False,
                    "graded": True,
                    "options": {
                        "correct": correct_order,
                        "padding": True,
                        "layout": layout,
                        "height": "normal",
                    },
                    "version": {"major": 0, "minor": 0},
                },
            },
        },
        **BASE_ITEM,
    }
    return item


ITEMS: dict[str, dict] = {}

# --- Math: Counting 1-5 ---
ITEMS["counting_1_5_item_1"] = image_radio_item(
    "counting_1_5_item_1",
    choices=[
        {
            "image_id": "img_3apples",
            "alt": "Three apples",
            "correct": True,
            "url": "https://placehold.co/200x200?text=3",
        },
        {
            "image_id": "img_5apples",
            "alt": "Five apples",
            "correct": False,
            "url": "https://placehold.co/200x200?text=5",
        },
    ],
    prompt="Tap the picture that shows 3 apples",
)
ITEMS["counting_1_5_item_2"] = image_radio_item(
    "counting_1_5_item_2",
    choices=[
        {
            "image_id": "img_2star",
            "alt": "Two stars",
            "correct": True,
            "url": "https://placehold.co/200x200?text=2",
        },
        {
            "image_id": "img_4star",
            "alt": "Four stars",
            "correct": False,
            "url": "https://placehold.co/200x200?text=4",
        },
    ],
    prompt="Tap the picture that shows 2 stars",
)
ITEMS["counting_1_5_item_3"] = image_radio_item(
    "counting_1_5_item_3",
    choices=[
        {
            "image_id": "img_1fish",
            "alt": "One fish",
            "correct": True,
            "url": "https://placehold.co/200x200?text=1",
        },
        {
            "image_id": "img_3fish",
            "alt": "Three fish",
            "correct": False,
            "url": "https://placehold.co/200x200?text=3",
        },
        {
            "image_id": "img_5fish",
            "alt": "Five fish",
            "correct": False,
            "url": "https://placehold.co/200x200?text=5",
        },
    ],
    prompt="Tap the picture that shows 1 fish",
)

# --- Math: Counting 6-10 ---
ITEMS["counting_6_10_item_1"] = image_radio_item(
    "counting_6_10_item_1",
    choices=[
        {
            "image_id": "img_7dots",
            "alt": "Seven dots",
            "correct": True,
            "url": "https://placehold.co/200x200?text=7",
        },
        {
            "image_id": "img_9dots",
            "alt": "Nine dots",
            "correct": False,
            "url": "https://placehold.co/200x200?text=9",
        },
    ],
    prompt="Tap the picture that shows 7 dots",
)
ITEMS["counting_6_10_item_2"] = image_radio_item(
    "counting_6_10_item_2",
    choices=[
        {
            "image_id": "img_8balls",
            "alt": "Eight balls",
            "correct": True,
            "url": "https://placehold.co/200x200?text=8",
        },
        {
            "image_id": "img_6balls",
            "alt": "Six balls",
            "correct": False,
            "url": "https://placehold.co/200x200?text=6",
        },
        {
            "image_id": "img_10balls",
            "alt": "Ten balls",
            "correct": False,
            "url": "https://placehold.co/200x200?text=10",
        },
    ],
    prompt="Tap the picture that shows 8 balls",
)
ITEMS["counting_6_10_item_3"] = image_radio_item(
    "counting_6_10_item_3",
    choices=[
        {
            "image_id": "img_4blocks",
            "alt": "Four blocks",
            "correct": False,
            "url": "https://placehold.co/200x200?text=4",
        },
        {
            "image_id": "img_9blocks",
            "alt": "Nine blocks",
            "correct": True,
            "url": "https://placehold.co/200x200?text=9",
        },
    ],
    prompt="Tap the picture that shows 9 blocks",
)

# --- Math: Shape Recognition ---
ITEMS["shape_recognition_item_1"] = image_radio_item(
    "shape_recognition_item_1",
    choices=[
        {
            "image_id": "img_circle",
            "alt": "A circle",
            "correct": True,
            "url": "https://placehold.co/200x200?text=%E2%97%8B",
        },
        {
            "image_id": "img_square",
            "alt": "A square",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%E2%96%BD",
        },
    ],
    prompt="Tap the circle",
)
ITEMS["shape_recognition_item_2"] = image_radio_item(
    "shape_recognition_item_2",
    choices=[
        {
            "image_id": "img_triangle",
            "alt": "A triangle",
            "correct": True,
            "url": "https://placehold.co/200x200?text=%E2%96%B3",
        },
        {
            "image_id": "img_circle2",
            "alt": "A circle",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%E2%97%8B",
        },
    ],
    prompt="Tap the triangle",
)
ITEMS["shape_recognition_item_3"] = image_radio_item(
    "shape_recognition_item_3",
    choices=[
        {
            "image_id": "img_circle3",
            "alt": "A circle",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%E2%97%8B",
        },
        {
            "image_id": "img_square3",
            "alt": "A square",
            "correct": True,
            "url": "https://placehold.co/200x200?text=%E2%96%A1",
        },
        {
            "image_id": "img_triangle3",
            "alt": "A triangle",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%E2%96%B3",
        },
    ],
    prompt="Tap the square",
)

# --- Math: Size Comparison ---
ITEMS["size_comparison_item_1"] = image_radio_item(
    "size_comparison_item_1",
    choices=[
        {
            "image_id": "img_bigbear",
            "alt": "A big bear",
            "correct": True,
            "url": "https://placehold.co/300x300?text=BIG",
        },
        {
            "image_id": "img_smallbear",
            "alt": "A small bear",
            "correct": False,
            "url": "https://placehold.co/100x100?text=small",
        },
    ],
    prompt="Tap the big bear",
)
ITEMS["size_comparison_item_2"] = image_radio_item(
    "size_comparison_item_2",
    choices=[
        {
            "image_id": "img_manyfish",
            "alt": "Many fish",
            "correct": True,
            "url": "https://placehold.co/300x200?text=MORE",
        },
        {
            "image_id": "img_fewfish",
            "alt": "Few fish",
            "correct": False,
            "url": "https://placehold.co/100x200?text=less",
        },
    ],
    prompt="Tap the picture that has MORE fish",
)
ITEMS["size_comparison_item_3"] = image_radio_item(
    "size_comparison_item_3",
    choices=[
        {
            "image_id": "img_bigdog",
            "alt": "A big dog",
            "correct": True,
            "url": "https://placehold.co/300x300?text=BIG",
        },
        {
            "image_id": "img_smalldog",
            "alt": "A small dog",
            "correct": False,
            "url": "https://placehold.co/100x100?text=small",
        },
        {
            "image_id": "img_bigcat",
            "alt": "A big cat",
            "correct": False,
            "url": "https://placehold.co/300x300?text=BIG",
        },
    ],
    prompt="Tap the big dog",
)

# --- Math: Pattern Recognition AB ---
ITEMS["pattern_recognition_ab_item_1"] = image_radio_item(
    "pattern_recognition_ab_item_1",
    choices=[
        {
            "image_id": "img_circle_red",
            "alt": "Red circle",
            "correct": True,
            "url": "https://placehold.co/200x200?text=%E2%97%8B",
        },
        {
            "image_id": "img_square_blue",
            "alt": "Blue square",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%E2%96%A1",
        },
    ],
    prompt="Circle, square, circle, square, circle... what comes next? Tap the circle.",
)
ITEMS["pattern_recognition_ab_item_2"] = sorter_item(
    "pattern_recognition_ab_item_2",
    correct_order=["circle", "square", "circle", "square"],
    prompt="Put the shapes in order: circle, square, circle, square",
)
ITEMS["pattern_recognition_ab_item_3"] = image_radio_item(
    "pattern_recognition_ab_item_3",
    choices=[
        {
            "image_id": "img_red_circle",
            "alt": "Red circle",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%E2%97%8B",
        },
        {
            "image_id": "img_red_square",
            "alt": "Red square",
            "correct": True,
            "url": "https://placehold.co/200x200?text=%E2%96%A1",
        },
    ],
    prompt="Red, blue, red, blue, red... what comes next? Tap the blue square.",
)

# --- Math: Pattern Recognition ABC ---
ITEMS["pattern_recognition_abc_item_1"] = image_radio_item(
    "pattern_recognition_abc_item_1",
    choices=[
        {
            "image_id": "img_circle_abc",
            "alt": "Circle",
            "correct": True,
            "url": "https://placehold.co/200x200?text=%E2%97%8B",
        },
        {
            "image_id": "img_star_abc",
            "alt": "Star",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%E2%98%85",
        },
    ],
    prompt="Circle, square, star, circle, square, star, circle, square... what comes next? Tap circle.",
)
ITEMS["pattern_recognition_abc_item_2"] = sorter_item(
    "pattern_recognition_abc_item_2",
    correct_order=["circle", "square", "star", "circle", "square", "star"],
    prompt="Put the shapes in ABC order: circle, square, star, circle, square, star",
)
ITEMS["pattern_recognition_abc_item_3"] = image_radio_item(
    "pattern_recognition_abc_item_3",
    choices=[
        {
            "image_id": "img_red_abc",
            "alt": "Red circle",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%E2%97%8B",
        },
        {
            "image_id": "img_green_abc",
            "alt": "Green triangle",
            "correct": True,
            "url": "https://placehold.co/200x200?text=%E2%96%B3",
        },
    ],
    prompt="Red circle, blue square, green triangle, red circle, blue square... what comes next? Tap green triangle.",
)

# --- Lang: Phoneme Awareness Initial Sounds ---
ITEMS["phoneme_awareness_initial_sounds_item_1"] = image_radio_item(
    "phoneme_awareness_initial_sounds_item_1",
    choices=[
        {
            "image_id": "img_bus",
            "alt": "A bus",
            "correct": True,
            "url": "https://placehold.co/200x200?text=bus",
        },
        {
            "image_id": "img_cat",
            "alt": "A cat",
            "correct": False,
            "url": "https://placehold.co/200x200?text=cat",
        },
    ],
    prompt="Which word starts with the /b/ sound? Tap the picture.",
)
ITEMS["phoneme_awareness_initial_sounds_item_2"] = image_radio_item(
    "phoneme_awareness_initial_sounds_item_2",
    choices=[
        {
            "image_id": "img_sun",
            "alt": "The sun",
            "correct": True,
            "url": "https://placehold.co/200x200?text=sun",
        },
        {
            "image_id": "img_moon",
            "alt": "The moon",
            "correct": False,
            "url": "https://placehold.co/200x200?text=moon",
        },
        {
            "image_id": "img_dog",
            "alt": "A dog",
            "correct": False,
            "url": "https://placehold.co/200x200?text=dog",
        },
    ],
    prompt="Which word starts with the /s/ sound? Tap the picture.",
)

# --- Lang: Rhyme Recognition ---
ITEMS["rhyme_recognition_item_1"] = image_radio_item(
    "rhyme_recognition_item_1",
    choices=[
        {
            "image_id": "img_cat_rhyme",
            "alt": "A cat",
            "correct": True,
            "url": "https://placehold.co/200x200?text=cat",
        },
        {
            "image_id": "img_dog_rhyme",
            "alt": "A dog",
            "correct": False,
            "url": "https://placehold.co/200x200?text=dog",
        },
    ],
    prompt="Which word rhymes with 'hat'? Tap the picture.",
)
ITEMS["rhyme_recognition_item_2"] = image_radio_item(
    "rhyme_recognition_item_2",
    choices=[
        {
            "image_id": "img_log",
            "alt": "A log",
            "correct": False,
            "url": "https://placehold.co/200x200?text=log",
        },
        {
            "image_id": "img_frog",
            "alt": "A frog",
            "correct": True,
            "url": "https://placehold.co/200x200?text=frog",
        },
        {
            "image_id": "img_bed",
            "alt": "A bed",
            "correct": False,
            "url": "https://placehold.co/200x200?text=bed",
        },
    ],
    prompt="Which word rhymes with 'dog'? Tap the picture.",
)

# --- Lang: Vocabulary Animal Names ---
ITEMS["vocabulary_animal_names_item_1"] = image_radio_item(
    "vocabulary_animal_names_item_1",
    choices=[
        {
            "image_id": "img_cow",
            "alt": "A cow",
            "correct": True,
            "url": "https://placehold.co/200x200?text=cow",
        },
        {
            "image_id": "img_duck",
            "alt": "A duck",
            "correct": False,
            "url": "https://placehold.co/200x200?text=duck",
        },
    ],
    prompt="Tap the cow!",
)
ITEMS["vocabulary_animal_names_item_2"] = image_radio_item(
    "vocabulary_animal_names_item_2",
    choices=[
        {
            "image_id": "img_pig",
            "alt": "A pig",
            "correct": False,
            "url": "https://placehold.co/200x200?text=pig",
        },
        {
            "image_id": "img_horse",
            "alt": "A horse",
            "correct": True,
            "url": "https://placehold.co/200x200?text=horse",
        },
        {
            "image_id": "img_sheep",
            "alt": "A sheep",
            "correct": False,
            "url": "https://placehold.co/200x200?text=sheep",
        },
    ],
    prompt="Tap the horse!",
)

# --- Lang: Vocabulary Color Names ---
ITEMS["vocabulary_color_names_item_1"] = image_radio_item(
    "vocabulary_color_names_item_1",
    choices=[
        {
            "image_id": "img_red_color",
            "alt": "Red",
            "correct": True,
            "url": "https://placehold.co/200x200/ff0000?text=RED",
        },
        {
            "image_id": "img_blue_color",
            "alt": "Blue",
            "correct": False,
            "url": "https://placehold.co/200x200/0000ff?text=BLUE",
        },
    ],
    prompt="Tap the color RED",
)
ITEMS["vocabulary_color_names_item_2"] = image_radio_item(
    "vocabulary_color_names_item_2",
    choices=[
        {
            "image_id": "img_yellow_color",
            "alt": "Yellow",
            "correct": False,
            "url": "https://placehold.co/200x200/ffff00?text=YELLOW",
        },
        {
            "image_id": "img_green_color",
            "alt": "Green",
            "correct": True,
            "url": "https://placehold.co/200x200/00ff00?text=GREEN",
        },
        {
            "image_id": "img_red_color2",
            "alt": "Red",
            "correct": False,
            "url": "https://placehold.co/200x200/ff0000?text=RED",
        },
    ],
    prompt="Tap the color GREEN",
)

# --- Lang: Vocabulary Action Words ---
ITEMS["vocabulary_action_words_item_1"] = image_radio_item(
    "vocabulary_action_words_item_1",
    choices=[
        {
            "image_id": "img_running",
            "alt": "A child running",
            "correct": True,
            "url": "https://placehold.co/200x200?text=run",
        },
        {
            "image_id": "img_sleeping",
            "alt": "A child sleeping",
            "correct": False,
            "url": "https://placehold.co/200x200?text=sleep",
        },
    ],
    prompt="Tap the picture of RUNNING",
)
ITEMS["vocabulary_action_words_item_2"] = image_radio_item(
    "vocabulary_action_words_item_2",
    choices=[
        {
            "image_id": "img_eating",
            "alt": "A child eating",
            "correct": True,
            "url": "https://placehold.co/200x200?text=eat",
        },
        {
            "image_id": "img_jumping",
            "alt": "A child jumping",
            "correct": False,
            "url": "https://placehold.co/200x200?text=jump",
        },
        {
            "image_id": "img_sleeping2",
            "alt": "A child sleeping",
            "correct": False,
            "url": "https://placehold.co/200x200?text=sleep",
        },
    ],
    prompt="Tap the picture of EATING",
)

# --- Lang: Letter Recognition A-E ---
ITEMS["letter_recognition_abcde_item_1"] = image_radio_item(
    "letter_recognition_abcde_item_1",
    choices=[
        {
            "image_id": "img_letter_a",
            "alt": "Letter A",
            "correct": True,
            "url": "https://placehold.co/200x200?text=A",
        },
        {
            "image_id": "img_letter_d",
            "alt": "Letter D",
            "correct": False,
            "url": "https://placehold.co/200x200?text=D",
        },
    ],
    prompt="Tap the letter A",
)
ITEMS["letter_recognition_abcde_item_2"] = image_radio_item(
    "letter_recognition_abcde_item_2",
    choices=[
        {
            "image_id": "img_letter_b",
            "alt": "Letter B",
            "correct": False,
            "url": "https://placehold.co/200x200?text=B",
        },
        {
            "image_id": "img_letter_c",
            "alt": "Letter C",
            "correct": True,
            "url": "https://placehold.co/200x200?text=C",
        },
        {
            "image_id": "img_letter_e",
            "alt": "Letter E",
            "correct": False,
            "url": "https://placehold.co/200x200?text=E",
        },
    ],
    prompt="Tap the letter C",
)

# --- Approaches: Cause & Effect Physical ---
ITEMS["cause_effect_physical_item_1"] = image_radio_item(
    "cause_effect_physical_item_1",
    choices=[
        {
            "image_id": "img_ball_hit",
            "alt": "Ball being hit and moving",
            "correct": True,
            "url": "https://placehold.co/200x200?text=hit+%3E",
        },
        {
            "image_id": "img_ball_still",
            "alt": "Ball not being touched",
            "correct": False,
            "url": "https://placehold.co/200x200?text=still",
        },
    ],
    prompt="What happens when you push a ball? Tap the picture.",
)
ITEMS["cause_effect_physical_item_2"] = image_radio_item(
    "cause_effect_physical_item_2",
    choices=[
        {
            "image_id": "img_tower_fall",
            "alt": "Tower falling after being pushed",
            "correct": True,
            "url": "https://placehold.co/200x200?text=fall",
        },
        {
            "image_id": "img_tower_stand",
            "alt": "Tower standing still",
            "correct": False,
            "url": "https://placehold.co/200x200?text=stand",
        },
    ],
    prompt="What happens when you push a block tower? Tap the picture.",
)

# --- Approaches: Cause & Effect Social ---
ITEMS["cause_effect_social_item_1"] = image_radio_item(
    "cause_effect_social_item_1",
    choices=[
        {
            "image_id": "img_smile",
            "alt": "A smiling face",
            "correct": True,
            "url": "https://placehold.co/200x200?text=%F0%9F%98%8A",
        },
        {
            "image_id": "img_frown",
            "alt": "A frowning face",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%F0%9F%98%9E",
        },
    ],
    prompt="When you share a toy, how does your friend feel? Tap the face.",
)
ITEMS["cause_effect_social_item_2"] = image_radio_item(
    "cause_effect_social_item_2",
    choices=[
        {
            "image_id": "img_happy_friends",
            "alt": "Happy children playing together",
            "correct": True,
            "url": "https://placehold.co/200x200?text=%F0%9F%91%AB",
        },
        {
            "image_id": "img_sad_alone",
            "alt": "A sad child alone",
            "correct": False,
            "url": "https://placehold.co/200x200?text=%F0%9F%98%A2",
        },
    ],
    prompt="When you say nice words, how does your friend feel? Tap the picture.",
)

# --- Approaches: Persistence Try Again ---
ITEMS["persistence_try_again_item_1"] = image_radio_item(
    "persistence_try_again_item_1",
    choices=[
        {
            "image_id": "img_try_again",
            "alt": "A child trying again",
            "correct": True,
            "url": "https://placehold.co/200x200?text=try+again",
        },
        {
            "image_id": "img_give_up",
            "alt": "A child giving up",
            "correct": False,
            "url": "https://placehold.co/200x200?text=give+up",
        },
    ],
    prompt="Your block tower fell. What should you do? Tap the picture.",
)
ITEMS["persistence_try_again_item_2"] = image_radio_item(
    "persistence_try_again_item_2",
    choices=[
        {
            "image_id": "img_ask_help",
            "alt": "A child asking for help",
            "correct": True,
            "url": "https://placehold.co/200x200?text=help",
        },
        {
            "image_id": "img_cry",
            "alt": "A child crying",
            "correct": False,
            "url": "https://placehold.co/200x200?text=cry",
        },
    ],
    prompt="Something is too hard. What can you do? Tap the picture.",
)

# --- Approaches: Curiosity Following ---
ITEMS["curiosity_following_item_1"] = image_radio_item(
    "curiosity_following_item_1",
    choices=[
        {
            "image_id": "img_explore",
            "alt": "A child exploring a new toy",
            "correct": True,
            "url": "https://placehold.co/200x200?text=explore",
        },
        {
            "image_id": "img_walk_away",
            "alt": "A child walking away",
            "correct": False,
            "url": "https://placehold.co/200x200?text=walk+away",
        },
    ],
    prompt="You see a new toy. What should you do? Tap the picture.",
)
ITEMS["curiosity_following_item_2"] = image_radio_item(
    "curiosity_following_item_2",
    choices=[
        {
            "image_id": "img_touch_leaf",
            "alt": "A child touching a leaf",
            "correct": True,
            "url": "https://placehold.co/200x200?text=touch",
        },
        {
            "image_id": "img_ignore_leaf",
            "alt": "A child ignoring a leaf",
            "correct": False,
            "url": "https://placehold.co/200x200?text=ignore",
        },
    ],
    prompt="You found a leaf on the ground. What could you do? Tap the picture.",
)

# --- Approaches: Turn-Taking Awareness ---
ITEMS["turn_taking_awareness_item_1"] = image_radio_item(
    "turn_taking_awareness_item_1",
    choices=[
        {
            "image_id": "img_share_turn",
            "alt": "Children taking turns",
            "correct": True,
            "url": "https://placehold.co/200x200?text=turn",
        },
        {
            "image_id": "img_grab",
            "alt": "A child grabbing a toy",
            "correct": False,
            "url": "https://placehold.co/200x200?text=grab",
        },
    ],
    prompt="Two children want the same toy. What should they do? Tap the picture.",
)
ITEMS["turn_taking_awareness_item_2"] = image_radio_item(
    "turn_taking_awareness_item_2",
    choices=[
        {
            "image_id": "img_wait_turn",
            "alt": "A child waiting patiently",
            "correct": True,
            "url": "https://placehold.co/200x200?text=wait",
        },
        {
            "image_id": "img_push",
            "alt": "A child pushing",
            "correct": False,
            "url": "https://placehold.co/200x200?text=push",
        },
    ],
    prompt="It's your friend's turn. What should you do? Tap the picture.",
)

# --- Approaches: Sequence Understanding ---
ITEMS["sequence_understanding_first_then_last_item_1"] = sorter_item(
    "sequence_understanding_first_then_last_item_1",
    correct_order=["First", "Then", "Last"],
    prompt="Put these in order: what happens first, then, and last?",
)
ITEMS["sequence_understanding_first_then_last_item_2"] = sorter_item(
    "sequence_understanding_first_then_last_item_2",
    correct_order=["Plant seed", "Water it", "Flower grows"],
    prompt="Put the plant-growing steps in order: first, then, last.",
)

# --- Write all items ---
for item_id, item_data in ITEMS.items():
    path = ITEMS_DIR / f"{item_id}.json"
    with open(path, "w") as f:
        json.dump(item_data, f, indent=2)
    print(f"Wrote {path.name}")

print(f"\nDone. {len(ITEMS)} items written to {ITEMS_DIR}")
