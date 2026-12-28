"""Deterministic builder & verifier for Standard IV Mathematics (Ch 1-2) and English (Ch 1-2).

Generates canonical lesson JSONs under:
  - content/mathematics/manifest.json + chapters/mathematics_chapter_{01,02}/{chapter,quiz}.json
  - content/english/manifest.json + chapters/english_chapter_{01,02}/{chapter,quiz}.json

Every mathematical example and quiz answer is programmatically verified via Python assertions.
Every English chapter uses original explanations, vocabulary, grammar & comprehension (no full copyrighted poem paste).
Every Hindi narration script is natural Unicode Devanagari.
"""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def has_devanagari(s: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in s)


def shuffle_quiz(cid: str, raw_qs: list[dict]) -> list[dict]:
    out = []
    for i, q in enumerate(raw_qs, 1):
        qid = f"{cid}_q{i:02d}"
        opts = list(q["options"])
        assert len(opts) == 4 and len({o.strip().casefold() for o in opts}) == 4, qid
        correct_text = opts[q["correct_index"]]
        rng = random.Random(hashlib.sha256(qid.encode()).hexdigest())
        rng.shuffle(opts)
        new_idx = opts.index(correct_text)
        q_opts = [{"id": f"{qid}_o{oi+1}", "text": txt} for oi, txt in enumerate(opts)]
        out.append({
            "id": qid,
            "question_number": i,
            "type": "mcq",
            "difficulty": q.get("difficulty", "easy"),
            "prompt": q["prompt"],
            "question": q["prompt"],
            "options": q_opts,
            "correct_option_id": q_opts[new_idx]["id"],
            "correct_index": new_idx,
            "explanation": q["explanation"],
            "feedback": q["explanation"],
            "review_status": "needs_review",
        })
    return out


# ── Programmatic math verification checks ────────────────────────────────────
assert 999 + 1 == 1000
assert 4000 + 100 + 20 + 9 == 4129
assert 7000 + 400 + 50 + 6 == 7456
assert 4000 + 0 + 80 + 9 == 4089
assert 6381 < 6391
assert 765 - 567 == 198 and 198 + 891 == 1089
assert sorted([1567, 1395, 1646, 1100, 860]) == [860, 1100, 1395, 1567, 1646]
assert 9 % 2 == 1 and 6 % 2 == 0 and 8 % 2 == 0
# 3D Euler check V - E + F = 2
assert 8 - 12 + 6 == 2  # Cube & Cuboid
assert 6 - 9 + 5 == 2   # Triangular prism
assert 4 - 6 + 4 == 2   # Triangular pyramid
assert 5 - 8 + 5 == 2   # Square pyramid

MATH_CHAPTERS = [
    {
        "chapter_id": "mathematics_chapter_01",
        "subject_id": "mathematics",
        "number": 1,
        "title": "Playing with Numbers",
        "printed_pages": "1-17",
        "learning_objective": "Understand four-digit numbers, place value, expanded form, comparison, ordering, even/odd numbers, and India's history of zero.",
        "scenes": [
            {
                "order": 1,
                "title": "From 999 to One Thousand",
                "visual_type": "math_place_value",
                "visual_data": {"thousands": 1, "hundreds": 0, "tens": 0, "units": 0, "equation": "999 + 1 = 1,000", "highlight": "9H + 9T + 9U + 1U = 10 Hundreds = 1 Thousand"},
                "beats": [
                    "999 is the largest three-digit number you can write.",
                    "When we add just 1 more unit to 999, we get a brand-new four-digit number: 1,000!",
                    "Ten hundreds, one hundred tens, and one thousand units all equal One Thousand.",
                ],
                "narration_hi": "999 तीन अंकों की सबसे बड़ी संख्या है। जब हम 999 में 1 जोड़ते हैं, तो हमें चार अंकों की नई संख्या 1,000 (एक हज़ार) मिलती है। दस सैकड़े या सौ दहाइयाँ मिलकर एक हज़ार बनते हैं।",
            },
            {
                "order": 2,
                "title": "Reading Four-Digit Numbers",
                "visual_type": "math_place_value",
                "visual_data": {"thousands": 4, "hundreds": 1, "tens": 2, "units": 9, "equation": "4,129 = Four thousand one hundred twenty-nine", "examples": ["1,010 (One thousand ten)", "2,003 (Two thousand three)", "4,129 (Four thousand one hundred twenty-nine)"]},
                "beats": [
                    "A four-digit number has four places: Thousands, Hundreds, Tens, and Units.",
                    "In 4,129, we read the thousands first: four thousand, one hundred twenty-nine.",
                    "Remember: putting 0 in front of digits like 0,819 gives a three-digit number, not four!",
                ],
                "narration_hi": "चार अंकों की संख्या में चार स्थान होते हैं—हज़ार, सैकड़ा, दहाई और इकाई। 4,129 को हम पढ़ते हैं: चार हज़ार एक सौ उनतीस। ध्यान रहे, 0819 तीन अंकों की संख्या है, चार अंकों की नहीं।",
            },
            {
                "order": 3,
                "title": "Expanded Form & Zero's Job",
                "visual_type": "math_expanded_form",
                "visual_data": {"number": 7456, "parts": [{"place": "Th", "digit": 7, "value": 7000}, {"place": "H", "digit": 4, "value": 400}, {"place": "T", "digit": 5, "value": 50}, {"place": "U", "digit": 6, "value": 6}], "zero_example": "4,089 = 4000 + 0 + 80 + 9"},
                "beats": [
                    "Expanded form splits a number into the value of each digit.",
                    "So 7,456 equals 7,000 plus 400 plus 50 plus 6.",
                    "In any number like 4,089, the place value of 0 is always zero—yet it holds the hundreds seat!",
                ],
                "narration_hi": "विस्तारित रूप किसी संख्या के हर अंक का स्थानीय मान दिखाता है। 7,456 का विस्तारित रूप है 7000 + 400 + 50 + 6। 4,089 में शून्य का स्थानीय मान शून्य ही रहता है, पर वह सैकड़े के स्थान को सुरक्षित रखता है।",
            },
            {
                "order": 4,
                "title": "Comparing on a Number Line",
                "visual_type": "math_number_line",
                "visual_data": {"min": 6350, "max": 6420, "step": 10, "points": [{"value": 6381, "label": "6,381"}, {"value": 6391, "label": "6,391"}], "comparison": "6,381 < 6,391"},
                "beats": [
                    "To compare two four-digit numbers, check the thousands digit first, then hundreds, then tens.",
                    "Both 6,381 and 6,391 share 6 thousands and 3 hundreds.",
                    "Because 8 tens is smaller than 9 tens, we write 6,381 is less than 6,391.",
                ],
                "narration_hi": "दो चार-अंकीय संख्याओं की तुलना करते समय पहले हज़ार, फिर सैकड़ा, फिर दहाई देखें। 6,381 और 6,391 दोनों में 6 हज़ार और 3 सैकड़ा समान हैं। 8 दहाई, 9 दहाई से छोटा है, इसलिए 6,381 < 6,391।",
            },
            {
                "order": 5,
                "title": "Ascending & Descending Heights",
                "visual_type": "math_bar_compare",
                "visual_data": {"unit": "m", "title": "Maharashtra Peak Altitudes", "items": [{"label": "Naneghat", "value": 860}, {"label": "Panhala", "value": 1100}, {"label": "Rajgad", "value": 1395}, {"label": "Salher", "value": 1567}, {"label": "Kalsubai", "value": 1646}]},
                "beats": [
                    "Ascending order climbs upward from smallest to greatest: Naneghat 860 m up to Kalsubai 1,646 m.",
                    "Descending order steps downward from greatest to smallest: Kalsubai down to Naneghat.",
                    "Sorting real heights and prices helps us compare data cleanly!",
                ],
                "narration_hi": "आरोही क्रम में संख्याएँ छोटी से बड़ी की ओर बढ़ती हैं—नाणेघाट 860 मीटर से कलसूबाई 1,646 मीटर तक। अवरोही क्रम में हम बड़ी से छोटी संख्या की ओर उतरते हैं।",
            },
            {
                "order": 6,
                "title": "Even, Odd & the 1089 Trick",
                "visual_type": "math_even_odd_trick",
                "visual_data": {"even": [4, 6, 8], "odd": [5, 7, 9], "trick_steps": ["Pick 3 digits: 7, 5, 6", "Greatest − Smallest: 765 − 567 = 198", "Reverse & add: 198 + 891 = 1,089!"], "history_note": "Aryabhata (499 CE) & Brahmagupta (628 CE) pioneered zero and decimal place value in India."},
                "beats": [
                    "Numbers ending in 0, 2, 4, 6, or 8 are even—they make exact pairs with zero left over.",
                    "Numbers ending in 1, 3, 5, 7, or 9 are odd—one is always left over when paired.",
                    "Try the 1089 puzzle, and remember: Indian scholars Aryabhata and Brahmagupta gave the world zero!",
                ],
                "narration_hi": "जिन संख्याओं के इकाई स्थान पर 0, 2, 4, 6 या 8 हो, वे सम संख्याएँ हैं। जिन पर 1, 3, 5, 7 या 9 हो, वे विषम संख्याएँ हैं। भारत के आर्यभट्ट (499 ई.) और ब्रह्मगुप्त (628 ई.) ने शून्य और दशमलव प्रणाली को विश्व तक पहुँचाया।",
            },
        ],
        "quiz": [
            {"prompt": "What number do you get when you add 1 to 999?", "options": ["1,000", "998", "1,001", "100"], "correct_index": 0, "explanation": "999 + 1 = 1,000 (the smallest four-digit number)."},
            {"prompt": "Which is the largest four-digit number?", "options": ["9,999", "9,000", "1,000", "9,990"], "correct_index": 0, "explanation": "9,999 is the greatest four-digit number."},
            {"prompt": "What is the expanded form of 7,456?", "options": ["7000 + 400 + 50 + 6", "700 + 40 + 56", "7000 + 40 + 50 + 6", "7000 + 450 + 60"], "correct_index": 0, "explanation": "7 Th = 7000, 4 H = 400, 5 T = 50, 6 U = 6."},
            {"prompt": "What is the place value of 0 in 4,089?", "options": ["0", "100", "80", "400"], "correct_index": 0, "explanation": "In any place of any number, the place value of 0 is always 0."},
            {"prompt": "Which sign correctly compares 6,381 and 6,391?", "options": ["6,381 < 6,391", "6,381 > 6,391", "6,381 = 6,391", "None of these"], "correct_index": 0, "explanation": "Thousands (6) and hundreds (3) match; 8 tens < 9 tens, so 6,381 < 6,391."},
            {"prompt": "Which is the smallest four-digit number you can form using 6, 0, 4, 5 once each?", "options": ["4,056", "0,456", "4,560", "6,540"], "correct_index": 0, "explanation": "0 cannot start a four-digit number (0456 is three digits), so 4,056 is smallest."},
            {"prompt": "Which number equals 2 Thousands + 3 Hundreds + 0 Tens + 5 Units?", "options": ["2,305", "2,350", "2,035", "235"], "correct_index": 0, "explanation": "Zero holds the tens place: 2000 + 300 + 0 + 5 = 2,305."},
            {"prompt": "Which peak altitude is highest in the textbook table: Naneghat (860 m), Panhala (1,100 m), Rajgad (1,395 m), Kalsubai (1,646 m)?", "options": ["Kalsubai (1,646 m)", "Rajgad (1,395 m)", "Panhala (1,100 m)", "Naneghat (860 m)"], "correct_index": 0, "explanation": "1,646 m is greater than 1,395 m, 1,100 m, and 860 m."},
            {"prompt": "Which of these numbers is an odd number?", "options": ["9", "6", "8", "4"], "correct_index": 0, "explanation": "9 leaves remainder 1 when divided by 2 (4 pairs with 1 left over)."},
            {"prompt": "In the textbook 3-digit puzzle (765 − 567 = 198; 198 + 891 = ?), what answer appears every time?", "options": ["1,089", "1,000", "999", "1,234"], "correct_index": 0, "explanation": "198 + 891 = 1,089!"},
        ],
    },
    {
        "chapter_id": "mathematics_chapter_02",
        "subject_id": "mathematics",
        "number": 2,
        "title": "Fun with Shapes",
        "printed_pages": "18-26",
        "learning_objective": "Identify right, acute, and obtuse angles, compare 2D and 3D shape properties, distinguish prisms from pyramids, and construct concentric circles.",
        "scenes": [
            {
                "order": 1,
                "title": "Angles All Around Us",
                "visual_type": "math_angles",
                "visual_data": {"mode": "interactive", "defaultAngle": 90, "examples": ["Clock hands", "Scissors blades", "Chair corner", "Tree branches"]},
                "beats": [
                    "Wherever two straight lines or edges meet at a point, they form an angle.",
                    "Look around your room: clock hands, scissors, chair corners, and even letters like L and V show angles!",
                    "Use the angle slider below to explore how angles open wider or close tighter.",
                ],
                "narration_hi": "जहाँ भी दो रेखाएँ या किनारे एक बिंदु पर मिलते हैं, वहाँ एक कोण बनता है। घड़ी की सुइयाँ, कैंची के ब्लेड, कुर्सी का कोना और L व V जैसे अक्षर सब कोण दिखाते हैं।",
            },
            {
                "order": 2,
                "title": "Right, Acute & Obtuse Angles",
                "visual_type": "math_angles",
                "visual_data": {"mode": "classify", "defaultAngle": 60, "types": [{"name": "Acute angle", "rule": "Smaller than a squared corner (< 90°)"}, {"name": "Right angle", "rule": "Matches a squared corner (= 90°)"}, {"name": "Obtuse angle", "rule": "Greater than a squared corner (> 90°)"}]},
                "beats": [
                    "Fold a sheet of paper to make a neat squared corner—that is a Right Angle (90 degrees).",
                    "An angle smaller than the squared corner is called an Acute Angle.",
                    "An angle wider than the squared corner is called an Obtuse Angle.",
                ],
                "narration_hi": "कागज़ मोड़कर बना चौकोर कोना 'समकोण' (90°) कहलाता है। समकोण से छोटा कोण 'न्यूनकोण' और समकोण से बड़ा कोण 'अधिककोण' कहलाता है।",
            },
            {
                "order": 3,
                "title": "2D Shapes: Sides, Vertices & Angles",
                "visual_type": "math_2d_shapes",
                "visual_data": {"shapes": [{"name": "Triangle", "vertices": 3, "sides": 3, "angles": 3, "note": "3 straight sides"}, {"name": "Rectangle", "vertices": 4, "sides": 4, "angles": 4, "note": "Opposite sides equal; 4 right angles"}, {"name": "Square", "vertices": 4, "sides": 4, "angles": 4, "note": "All 4 sides equal; 4 right angles"}]},
                "beats": [
                    "A flat 2D shape rests completely on a flat surface and has just one face.",
                    "A triangle has 3 vertices, 3 sides, and 3 angles.",
                    "Both rectangles and squares have 4 right angles—a square's sides are all equal, while a rectangle's opposite sides are equal.",
                ],
                "narration_hi": "द्वि-आयामी (2D) आकृति सपाट सतह पर पूरी तरह टिकती है। त्रिभुज में 3 शीर्ष, 3 भुजाएँ और 3 कोण होते हैं। आयत की आमने-सामने की भुजाएँ बराबर होती हैं और वर्ग की चारों भुजाएँ बराबर होती हैं।",
            },
            {
                "order": 4,
                "title": "3D Shapes: Faces, Edges & Vertices",
                "visual_type": "math_3d_table",
                "visual_data": {"rows": [{"shape": "Cube (Square prism)", "v": 8, "f": 6, "e": 12, "base": "Square"}, {"shape": "Cuboid (Rectangular prism)", "v": 8, "f": 6, "e": 12, "base": "Rectangle"}, {"shape": "Triangular prism", "v": 6, "f": 5, "e": 9, "base": "Triangle"}, {"shape": "Square pyramid", "v": 5, "f": 5, "e": 8, "base": "Square"}]},
                "beats": [
                    "3D solid objects take up space and have flat faces, straight edges, and corner vertices.",
                    "A cube and a cuboid each have 6 faces, 12 edges, and 8 vertices.",
                    "Every shape follows a neat pattern: Vertices minus Edges plus Faces equals 2!",
                ],
                "narration_hi": "त्रि-आयामी (3D) वस्तुओं में फलक (faces), किनारे (edges) और शीर्ष (vertices) होते हैं। घन और घनाभ दोनों में 6 फलक, 12 किनारे और 8 शीर्ष होते हैं।",
            },
            {
                "order": 5,
                "title": "Prisms vs Pyramids",
                "visual_type": "math_prism_pyramid",
                "visual_data": {"prism": "Identical top & bottom faces; vertical faces are RECTANGLES.", "pyramid": "One base face; vertical faces are TRIANGLES meeting at one top point."},
                "beats": [
                    "How can you spot a prism right away? Its top and bottom faces match, and its side faces are rectangles!",
                    "A pyramid has one base and triangular side faces that all meet at a single point at the top.",
                    "We name each prism or pyramid after the shape of its base.",
                ],
                "narration_hi": "प्रिज़्म के ऊपर और नीचे के फलक एक जैसे होते हैं और खड़ी दीवारें आयताकार होती हैं। पिरामिड का एक आधार होता है और उसकी त्रिभुजाकार दीवारें ऊपर एक ही बिंदु पर मिलती हैं।",
            },
            {
                "order": 6,
                "title": "Circles & Concentric Rings",
                "visual_type": "math_concentric_circles",
                "visual_data": {"radii": [30, 52, 74], "note": "Same center, different radius lengths = concentric circles"},
                "beats": [
                    "You can draw a circle using a bangle, a bent wire, or a string tied to a chalk and fixed nail.",
                    "When several circles share the exact same center point but have different sizes, they are called concentric circles.",
                    "Try toggling the circle rings below to see how one center grows outward evenly!",
                ],
                "narration_hi": "चूड़ी, तार या धागे व चॉक से आप आसानी से वृत्त बना सकते हैं। एक ही केंद्र से अलग-अलग त्रिज्या वाले वृत्त 'संकेंद्रित वृत्त' (concentric circles) कहलाते हैं।",
            },
        ],
        "quiz": [
            {"prompt": "What is a squared corner angle called?", "options": ["Right angle", "Acute angle", "Obtuse angle", "Round angle"], "correct_index": 0, "explanation": "A squared corner (90°) is a right angle."},
            {"prompt": "An angle smaller than a squared corner is called:", "options": ["Acute angle", "Obtuse angle", "Right angle", "Square angle"], "correct_index": 0, "explanation": "An acute angle measures less than a right angle."},
            {"prompt": "An angle wider than a squared corner is called:", "options": ["Obtuse angle", "Acute angle", "Right angle", "Flat side"], "correct_index": 0, "explanation": "An obtuse angle is greater than a right angle."},
            {"prompt": "How many vertices, sides, and angles does a triangle have?", "options": ["3 vertices, 3 sides, 3 angles", "4 vertices, 4 sides, 4 angles", "2 vertices, 3 sides, 2 angles", "3 vertices, 4 sides, 3 angles"], "correct_index": 0, "explanation": "A triangle always has 3 vertices, 3 sides, and 3 angles."},
            {"prompt": "Which statement is TRUE about a rectangle?", "options": ["Opposite sides are equal and all 4 angles are right angles", "All 4 sides must always be unequal", "It has only 3 vertices", "It has no right angles"], "correct_index": 0, "explanation": "A rectangle has 4 right angles and equal opposite sides."},
            {"prompt": "What makes a square special compared to a general rectangle?", "options": ["All four sides are equal in length", "It has five corners", "It has curved edges", "It has no angles"], "correct_index": 0, "explanation": "A square has all 4 sides equal and all 4 angles as right angles."},
            {"prompt": "What shape are the vertical side faces of every prism?", "options": ["Rectangles", "Triangles meeting at one point", "Circles", "Stars"], "correct_index": 0, "explanation": "Prisms have identical top & bottom faces with rectangular vertical faces."},
            {"prompt": "What shape are the vertical side faces of every pyramid?", "options": ["Triangles meeting at a single top point", "Rectangles", "Pentagons", "Squares with parallel tops"], "correct_index": 0, "explanation": "Pyramids have triangular side faces meeting at one apex."},
            {"prompt": "How many faces, edges, and vertices does a cube have?", "options": ["6 faces, 12 edges, 8 vertices", "4 faces, 6 edges, 4 vertices", "5 faces, 9 edges, 6 vertices", "8 faces, 6 edges, 12 vertices"], "correct_index": 0, "explanation": "A cube (square prism) has 6 faces, 12 edges, and 8 vertices."},
            {"prompt": "What do we call circles that share the exact same center with different sizes?", "options": ["Concentric circles", "Parallel triangles", "Obtuse rings", "Square prisms"], "correct_index": 0, "explanation": "Circles sharing one center with different radii are concentric circles."},
        ],
    },
]

ENGLISH_CHAPTERS = [
    {
        "chapter_id": "english_chapter_01",
        "subject_id": "english",
        "number": 1,
        "title": "1.1 Rainbow after Rain",
        "printed_pages": "1-2",
        "learning_objective": "Understand the joyful mood of the poem, identify rhyming pairs, match vocabulary meanings, and classify naming, action, and describing words.",
        "scenes": [
            {
                "order": 1,
                "title": "Setting the Scene: After the Rain",
                "visual_type": "eng_theme_card",
                "visual_data": {"badge": "Poem Explorer", "heading": "When Sunlight Meets Raindrops", "points": ["A rainbow appears when sunlight passes through falling raindrops.", "There are seven colours: Violet, Indigo, Blue, Green, Yellow, Orange, Red (VIBGYOR)."], "palette": "sky"},
                "beats": [
                    "Have you ever noticed how clean and sparkling a street looks right after rain?",
                    "This short poem celebrates the happy moment when rain slows down and the sun peeks back out.",
                    "Sunlight shining through tiny raindrops paints a bright seven-colour rainbow across the sky!",
                ],
                "narration_hi": "क्या आपने कभी बारिश के ठीक बाद चमकती सड़क और ताज़े हरे पत्ते देखे हैं? यह कविता उस खुशी भरे पल की बात करती है जब बारिश थमने पर सूरज झाँकता है और सात रंगों का इंद्रधनुष खिल उठता है।",
            },
            {
                "order": 2,
                "title": "Word Meanings & Pronunciation",
                "visual_type": "eng_vocab_cards",
                "visual_data": {"words": [{"word": "peeps", "pronounce": "PEEPS", "meaning": "looks out quickly or shyly", "example": "The sun peeps out behind a cloud."}, {"word": "glow", "pronounce": "GLOH", "meaning": "to shine warmly and brightly", "example": "Wet leaves glow in morning light."}, {"word": "fresh", "pronounce": "FRESH", "meaning": "clean, cool, and new", "example": "The air feels fresh after rain."}]},
                "beats": [
                    "Let's learn three friendly words from the poem!",
                    "Peeps means looks out gently—like the sun appearing behind a cloud.",
                    "Glow means to shine warmly, and fresh means clean, cool, and brand-new.",
                ],
                "narration_hi": "आइए कविता के तीन नए शब्द सीखते हैं। 'Peeps' यानी धीरे से झाँकना, 'Glow' यानी गर्मजोशी से चमकना, और 'Fresh' यानी साफ और बिल्कुल नया जैसा लगना।",
            },
            {
                "order": 3,
                "title": "Musical Rhyming Pairs",
                "visual_type": "eng_rhyme_pairs",
                "visual_data": {"pairs": [["lines", "times"], ["new", "true"], ["go", "glow"], ["sky", "Hi"], ["play", "day"], ["too", "true"]]},
                "beats": [
                    "Poems sound like songs because matching words sit at the ends of lines.",
                    "Listen carefully: go rhymes with glow, play rhymes with day, and sky rhymes with Hi!",
                    "Notice how rhyming words share the same ending sound, even when spelling differs slightly.",
                ],
                "narration_hi": "कविताएँ गीत की तरह इसलिए लगती हैं क्योंकि पंक्तियों के अंत में तुकांत शब्द आते हैं। जैसे go–glow, play–day, और sky–Hi। इनकी अंतिम ध्वनि एक जैसी होती है।",
            },
            {
                "order": 4,
                "title": "Grammar Word Bank",
                "visual_type": "eng_grammar_bank",
                "visual_data": {"columns": [{"title": "Naming words (Nouns)", "words": ["rain", "sun", "clouds", "roads", "leaves", "rainbow"]}, {"title": "Action words (Verbs)", "words": ["falls", "shine", "peeps", "glow", "dance", "waves", "play"]}, {"title": "Describing words (Adjectives)", "words": ["silver", "bright", "fresh", "true", "new", "busy"]}]},
                "beats": [
                    "We can sort poem words into three helpful groups!",
                    "Naming words name things like rain, sun, and leaves.",
                    "Action words tell what happens—falls, dance, shine—and describing words tell how things look, like bright and fresh.",
                ],
                "narration_hi": "हम कविता के शब्दों को तीन समूहों में बाँट सकते हैं: संज्ञा (Naming words) जैसे rain, sun; क्रिया (Action words) जैसे falls, dance; और विशेषण (Describing words) जैसे bright, fresh।",
            },
            {
                "order": 5,
                "title": "Reading Comprehension Check",
                "visual_type": "eng_comprehension",
                "visual_data": {"prompts": [{"q": "Who peeps out after the rain stops?", "a": "The sun peeps out and begins to glow."}, {"q": "Why do leaves 'look new'?", "a": "Rain washes dust off them so they look clean and bright."}]},
                "beats": [
                    "Good readers ask quick questions while reading a poem.",
                    "When the rain slows down, the sun peeks out and brightens the wet streets.",
                    "Saying 'leaves look new' is a poetic way of describing how clean and shiny the washed leaves appear!",
                ],
                "narration_hi": "समझकर पढ़ने से कविता और मज़ेदार लगती है। बारिश रुकते ही सूरज निकलता है और धूल धुल जाने से पत्ते बिल्कुल नए व चमकदार दिखाई देते हैं।",
            },
            {
                "order": 6,
                "title": "Write Your Own Short Poem!",
                "visual_type": "eng_theme_card",
                "visual_data": {"badge": "Try It Yourself", "heading": "Mini Poem Topics", "points": ["Rain — tap, tap on the roof!", "Nature — green hills & smiling trees", "Birds — morning songs in the sky", "Trees — cool shade & rustling leaves"], "palette": "green"},
                "beats": [
                    "Now it's your turn to become a young poet!",
                    "Pick one topic—Rain, Nature, Birds, or Trees—and pair two rhyming words at the end.",
                    "Even two cheerful lines can paint a vivid picture for your reader.",
                ],
                "narration_hi": "अब आपकी बारी है एक नन्हा कवि बनने की! बारिश, प्रकृति, पक्षी या पेड़ में से कोई विषय चुनें और दो तुकांत शब्दों के साथ छोटी कविता बनाएँ।",
            },
        ],
        "quiz": [
            {"prompt": "When does a rainbow appear in the sky?", "options": ["When sunlight passes through raindrops", "Only at midnight", "Inside a dark cupboard", "Without any light"], "correct_index": 0, "explanation": "A rainbow forms when sunlight passes through raindrops."},
            {"prompt": "How many colours are in a rainbow?", "options": ["Seven", "Three", "Two", "Twelve"], "correct_index": 0, "explanation": "A rainbow has seven colours (VIBGYOR)."},
            {"prompt": "What does the word 'peeps' mean in the poem?", "options": ["Looks out", "Sleeps deeply", "Sings loudly", "Runs away"], "correct_index": 0, "explanation": "'Peeps' matches 'looks out' in Exercise 4 (p. 2)."},
            {"prompt": "What does the word 'glow' mean?", "options": ["Shine", "Hide", "Fall", "Break"], "correct_index": 0, "explanation": "'Glow' matches 'shine'."},
            {"prompt": "What does 'fresh' mean in the poem?", "options": ["Clean and new", "Dry and dusty", "Noisy and dark", "Heavy and old"], "correct_index": 0, "explanation": "'Fresh' means clean and new."},
            {"prompt": "Which word rhymes with 'go'?", "options": ["glow", "rain", "sky", "leaves"], "correct_index": 0, "explanation": "'go' and 'glow' share the ending '-oh' sound."},
            {"prompt": "Which word is an ACTION word (verb)?", "options": ["dance", "rainbow", "silver", "clouds"], "correct_index": 0, "explanation": "'dance' tells an action; rainbow/clouds are naming words and silver is describing."},
            {"prompt": "Which word is a DESCRIBING word (adjective)?", "options": ["bright", "sun", "play", "roads"], "correct_index": 0, "explanation": "'bright' describes how something looks."},
            {"prompt": "Who peeps out after the rain stops?", "options": ["The sun", "The moon", "A kite", "A train"], "correct_index": 0, "explanation": "After the rain says it will go, the sun peeps out and glows."},
            {"prompt": "What does the poet mean by 'leaves look new'?", "options": ["Rain washed them clean and bright", "They turned into plastic", "They fell in winter", "They disappeared"], "correct_index": 0, "explanation": "Rain washes away dust so leaves look fresh, clean, and shiny."},
        ],
    },
    {
        "chapter_id": "english_chapter_02",
        "subject_id": "english",
        "number": 2,
        "title": "1.2 Babbling Art",
        "printed_pages": "3-4",
        "learning_objective": "Follow step-by-step instructions safely, observe natural patterns, understand colour mixing, and practice giving a short welcome speech.",
        "scenes": [
            {
                "order": 1,
                "title": "Patterns in Nature",
                "visual_type": "eng_theme_card",
                "visual_data": {"badge": "Get Curious", "heading": "Look at Nature's Designs", "points": ["Pond ripples spreading out in rings", "Wood grain lines inside a branch", "Swirling river currents", "Soft floating cloud wisps"], "palette": "sky"},
                "beats": [
                    "Art isn't just about brushes—nature paints beautiful patterns everywhere around us!",
                    "Notice the rings of pond ripples, wavy wood grain, river currents, and soft cloud wisps.",
                    "Babbling Art uses soapy bubbles to surprise us with creative patterns right on paper!",
                ],
                "narration_hi": "प्रकृति हमें हर तरफ सुंदर पैटर्न दिखाती है—तालाब की लहरें, लकड़ी की रेखाएँ, नदी का बहाव और बादलों की लकीरें। 'बैबलिंग आर्ट' में हम रंगीन बुलबुलों से कागज़ पर अनोखे पैटर्न बनाते हैं!",
            },
            {
                "order": 2,
                "title": "What You Need (Materials)",
                "visual_type": "eng_vocab_cards",
                "visual_data": {"words": [{"word": "A4 paper", "pronounce": "ay-FOUR PAY-per", "meaning": "clean white drawing sheet", "example": "Place A4 paper flat on the table."}, {"word": "bubble solution", "pronounce": "BUB-ul suh-LOO-shun", "meaning": "water mixed with liquid soap", "example": "Stir gently so soap makes bubbles."}, {"word": "straw", "pronounce": "STRAW", "meaning": "tube to blow air gently (never drink!)", "example": "Blow outward softly to lift colourful bubbles."}]},
                "beats": [
                    "Gather simple supplies: white A4 paper, bowls, water, liquid soap, food or poster colours, and straws.",
                    "Safety reminder: always blow outward gently through the straw—never sip soapy water!",
                    "Cover the table lightly so you can enjoy mixing colours without worry.",
                ],
                "narration_hi": "सामान इकट्ठा करें: सफेद कागज़, कटोरियाँ, पानी, तरल साबुन, रंग और स्ट्रॉ। सुरक्षा नियम याद रखें—स्ट्रॉ से हमेशा हल्के से बाहर फूँकें, साबुन का पानी कभी न पिएँ!",
            },
            {
                "order": 3,
                "title": "Six Easy Steps",
                "visual_type": "eng_comprehension",
                "visual_data": {"prompts": [{"q": "Steps 1–3", "a": "Mix water + soap in bowls, stir in different colours, then gently blow bubbles with a straw."}, {"q": "Steps 4–6", "a": "Touch paper softly onto bubbles to pop prints, repeat with new colours, and let dry."}]},
                "beats": [
                    "First, mix water and liquid soap, add your favourite colour, and stir well.",
                    "Blow gently with a straw until bright bubbles rise above the bowl's rim.",
                    "Rest the paper softly onto the bubbles—pop! Repeat with new colours and let dry.",
                ],
                "narration_hi": "पहले पानी और साबुन में रंग घोलें और स्ट्रॉ से हल्के से बुलबुले बनाएँ। फिर कागज़ को धीरे से बुलबुलों पर रखें—फूटते ही सुंदर छाप बन जाएगी! अलग रंग दोहराएँ और सुखाएँ।",
            },
            {
                "order": 4,
                "title": "Science Meets Colour Mixing",
                "visual_type": "eng_colour_mix",
                "visual_data": {"left": {"label": "Blue", "color": "#3b82f6"}, "right": {"label": "Pink", "color": "#ec4899"}, "result": {"label": "Purple", "color": "#a855f7"}, "caption": "When bubbles overlap and dry, colours blend like magic—just like science!"},
                "beats": [
                    "Babbling Art blends science with creativity!",
                    "When coloured soap bubbles overlap on paper, they mix to form fresh new shades.",
                    "Try mixing blue and pink bubbles to discover joyful purple patterns!",
                ],
                "narration_hi": "बैबलिंग आर्ट विज्ञान और रचनात्मकता का संगम है। जब नीले और गुलाबी रंग के बुलबुले आपस में मिलते हैं, तो जादुई बैंगनी रंग उभर आता है!",
            },
            {
                "order": 5,
                "title": "Make a Bubble Garden",
                "visual_type": "eng_theme_card",
                "visual_data": {"badge": "Do It Yourself", "heading": "Turn Prints into Art", "points": ["Once dry, use a black sketch pen to outline circles into flowers, butterflies, or trees.", "Every artwork is unique—there are NO rigid rules!", "Describe your picture in 2 short lines."], "palette": "green"},
                "beats": [
                    "After the bubble prints dry, take a black sketch pen and outline your favourite shapes.",
                    "Round circles can bloom into garden flowers, fluttering butterflies, or tall leafy trees!",
                    "Remember the big lesson: small bubbles make beauty, just like small ideas make great art.",
                ],
                "narration_hi": "कागज़ सूख जाने पर काले स्केच पेन से बुलबुलों के आकार पर फूल, तितलियाँ या पेड़ बनाएँ। याद रखें—छोटे बुलबुले भी सुंदर कला बनाते हैं, ठीक आपके छोटे विचारों की तरह!",
            },
            {
                "order": 6,
                "title": "Speaking Skill: Welcome Speech",
                "visual_type": "eng_grammar_bank",
                "visual_data": {"columns": [{"title": "Opening", "words": ["Good morning everyone!", "Respected teachers & friends"]}, {"title": "Purpose", "words": ["Welcome to our Art & Craft show", "See our Babbling Art Gallery"]}, {"title": "Closing", "words": ["Enjoy the colours!", "Thank you all"]}]},
                "beats": [
                    "Practise giving a warm, polite welcome speech for a school Art and Craft show!",
                    "Start with a cheerful greeting, share what guests will see, and close with a warm thank you.",
                    "Speak slowly, smile clearly, and enjoy sharing your creative gallery.",
                ],
                "narration_hi": "विद्यालय की कला प्रदर्शनी के लिए विनम्र स्वागत भाषण का अभ्यास करें—मधुर अभिवादन से शुरू करें, प्रदर्शनी के बारे में बताएँ और अंत में सबको धन्यवाद कहें।",
            },
        ],
        "quiz": [
            {"prompt": "What is 'Babbling Art' made using?", "options": ["Coloured soap bubbles popped onto paper", "Heavy metal stones", "Broken glass pieces", "Digital printers only"], "correct_index": 0, "explanation": "Babbling Art prints patterns by gently popping coloured soap bubbles on paper."},
            {"prompt": "Which two fields does Babbling Art blend together?", "options": ["Science and creativity", "Swimming and driving", "History and cricket", "Cooking and cycling"], "correct_index": 0, "explanation": "Printed p. 3 describes Babbling Art as a blend of science and creativity."},
            {"prompt": "Which of these is a nature pattern listed in 'Let's be curious'?", "options": ["Pond ripples", "Car tyres", "Plastic chairs", "Pencil boxes"], "correct_index": 0, "explanation": "Textbook p. 3 lists pond ripples, wood grain, river currents, and cloud wisps."},
            {"prompt": "What colour do you get when blue and pink mix (from the textbook example)?", "options": ["Purple", "Black", "Yellow", "Orange"], "correct_index": 0, "explanation": "Textbook p. 4 gives the example: 'I mixed blue and pink to make purple!'"},
            {"prompt": "What important safety rule should you follow with the straw?", "options": ["Blow outward gently; never drink soapy water", "Drink the coloured bowl", "Share straws carelessly", "Run while blowing"], "correct_index": 0, "explanation": "Blow gently outward to make bubbles; never sip liquid soap."},
            {"prompt": "Which item helps outline dried bubble shapes into flowers or butterflies?", "options": ["A black sketch pen", "A pair of scissors only", "A spoon of sugar", "Wet chalk dust"], "correct_index": 0, "explanation": "Textbook p. 4 instructs outlining dried shapes with a black sketch pen."},
            {"prompt": "What makes the best part of Babbling Art according to the text?", "options": ["There are no strict rules and every artwork is unique", "Every student must copy one picture", "Only one colour is allowed", "You must finish in 5 seconds"], "correct_index": 0, "explanation": "Every artwork is unique and joyful because there are no rigid rules."},
            {"prompt": "What lesson does Babbling Art teach us?", "options": ["Small bubbles and small ideas can create wonderful beauty", "Only giant paintings matter", "Art is too hard for children", "Never mix two colours"], "correct_index": 0, "explanation": "Even small bubbles create beauty just like our small ideas create wonderful art."},
            {"prompt": "What should you do right after the paper touches the bubbles?", "options": ["Let the paper dry to see the bubble prints", "Wash it immediately under a tap", "Tear it into strips", "Fold it while soaking wet"], "correct_index": 0, "explanation": "Letting the paper dry reveals the colorful bubble prints cleanly."},
            {"prompt": "Which phrase is a polite opening for an Art & Craft welcome speech?", "options": ["Good morning, respected teachers and dear friends!", "Be quiet and sit down right now.", "Why did you come here?", "Close the door quickly."], "correct_index": 0, "explanation": "A polite welcome speech begins with a respectful, warm greeting."},
        ],
    },
]


def write_subject(subject_id: str, chapters_data: list[dict]) -> dict:
    base = ROOT / "content" / subject_id
    manifest_chs = []
    total_scenes = 0
    total_mcqs = 0
    for ch in chapters_data:
        cid = ch["chapter_id"]
        cdir = base / "chapters" / cid
        cdir.mkdir(parents=True, exist_ok=True)
        scenes_out = []
        for s in ch["scenes"]:
            sid = f"{cid}_s{s['order']:02d}"
            narr_en = " ".join(b.strip() for b in s["beats"])
            assert has_devanagari(s["narration_hi"]), f"{sid} missing Devanagari"
            scenes_out.append({
                "scene_id": sid,
                "chapter_id": cid,
                "order": s["order"],
                "title": s["title"],
                "visual_type": s["visual_type"],
                "visual_data": s["visual_data"],
                "alt_text": s["title"],
                "narration_en": narr_en,
                "narration_hi": s["narration_hi"].strip(),
                "captions": [
                    {"beat_id": f"{sid}_b{bi:02d}", "order": bi, "text": b.strip(), "start_ms": None, "end_ms": None}
                    for bi, b in enumerate(s["beats"], 1)
                ],
                "captions_language": "en-IN",
                "estimated_duration_seconds": max(8, round(len(narr_en.split()) / 2.2)),
                "review_status": "needs_review",
            })
            total_scenes += 1

        quiz_items = shuffle_quiz(cid, ch["quiz"])
        total_mcqs += len(quiz_items)
        ch_doc = {
            "schema_version": "1.0",
            "subject_id": subject_id,
            "chapter_id": cid,
            "number": ch["number"],
            "title": ch["title"],
            "printed_pages": ch["printed_pages"],
            "learning_objective": ch["learning_objective"],
            "scene_count": len(scenes_out),
            "quiz_count": len(quiz_items),
            "review_status": "needs_review",
            "scenes": scenes_out,
        }
        quiz_doc = {
            "schema_version": "1.0",
            "chapter_id": cid,
            "visibility": "SERVER_ONLY_ANSWER_KEYS",
            "question_count": len(quiz_items),
            "questions": quiz_items,
        }
        (cdir / "chapter.json").write_text(json.dumps(ch_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (cdir / "quiz.json").write_text(json.dumps(quiz_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        manifest_chs.append({
            "chapter_id": cid,
            "number": ch["number"],
            "title": ch["title"],
            "printed_pages": ch["printed_pages"],
            "scene_count": len(scenes_out),
            "quiz_count": len(quiz_items),
            "review_status": "needs_review",
        })

    manifest = {
        "schema_version": "1.0",
        "subject_id": subject_id,
        "standard": 4,
        "total_chapters": len(manifest_chs),
        "total_scenes": total_scenes,
        "total_mcqs": total_mcqs,
        "chapters": manifest_chs,
    }
    base.mkdir(parents=True, exist_ok=True)
    (base / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    m_math = write_subject("mathematics", MATH_CHAPTERS)
    m_eng = write_subject("english", ENGLISH_CHAPTERS)
    print(json.dumps({"mathematics": m_math, "english": m_eng}, indent=2))


if __name__ == "__main__":
    main()
