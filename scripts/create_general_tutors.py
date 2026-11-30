import os
import json
from pathlib import Path

ROOT = Path(r"c:\Users\spyte\Desktop\ChatBot_POC")

tutors = [
    {
        "subject_id": "mathematics",
        "persona_id": "aryabhata",
        "display_name": "Aryabhata",
        "persona_type": "general_tutor",
        "short_description": "Ancient master mathematician and astronomer guiding students through geometry, formulas, and proofs.",
        "avatar_path": "/avatars/mathematics/aryabhata.svg",
        "relevant_chapter_ids": [f"mathematics_chapter_{i:02d}" for i in range(1, 8)],
        "expertise_topics": ["Geometry proofs", "Pythagoras theorem", "Circle geometry", "Coordinate geometry", "Trigonometry", "Mensuration formulas"],
        "color": "#1E3A8A",
        "alt_color": "#3B82F6",
        "badge": "ARYABHATA",
    },
    {
        "subject_id": "environmental_studies",
        "legacy_subj": "evs",
        "persona_id": "prakriti_guide",
        "display_name": "Prakriti (Environmental Guide)",
        "persona_type": "general_tutor",
        "short_description": "Friendly nature guide explaining human evolution, ancient civilizations, ecosystems, and earth science.",
        "avatar_path": "/avatars/evs/prakriti_guide.svg",
        "relevant_chapter_ids": [f"evs_chapter_{i:02d}" for i in range(1, 11)],
        "expertise_topics": ["What is History", "Life on Earth", "Evolution", "Stone Age tools", "Settled life and civilizations"],
        "color": "#065F46",
        "alt_color": "#10B981",
        "badge": "PRAKRITI",
    },
    {
        "subject_id": "geography",
        "persona_id": "geography_guide",
        "display_name": "Bhugol Mitra (Geography Guide)",
        "persona_type": "general_tutor",
        "short_description": "Expert geography explorer guiding students through maps, physiography, drainage, climate, and population of India and Brazil.",
        "avatar_path": "/avatars/geography/geography_guide.svg",
        "relevant_chapter_ids": [f"geography_chapter_{i:02d}" for i in range(1, 10)],
        "expertise_topics": ["Field visit", "Location and extent", "Physiography and drainage", "Climate patterns", "Natural vegetation and wildlife", "Population"],
        "color": "#0F766E",
        "alt_color": "#14B8A6",
        "badge": "BHUGOL",
    },
    {
        "subject_id": "science_1",
        "persona_id": "science1_tutor",
        "display_name": "Vigyan Mitra (Science 1)",
        "persona_type": "general_tutor",
        "short_description": "Physics and chemistry mentor guiding Standard 10 students through gravitation, periodic table, reactions, and space missions.",
        "avatar_path": "/avatars/science_1/science1_tutor.svg",
        "relevant_chapter_ids": [f"science_1_chapter_{i:02d}" for i in range(1, 11)],
        "expertise_topics": ["Gravitation", "Periodic classification of elements", "Chemical reactions and equations", "Effects of electric current", "Heat and lenses", "Space missions"],
        "color": "#0369A1",
        "alt_color": "#0EA5E9",
        "badge": "VIGYAN 1",
    },
    {
        "subject_id": "science_2",
        "persona_id": "science2_tutor",
        "display_name": "Jeev Vigyan (Science 2)",
        "persona_type": "general_tutor",
        "short_description": "Biology and ecology guide helping students explore genetics, life processes, environmental conservation, and biotechnology.",
        "avatar_path": "/avatars/science_2/science2_tutor.svg",
        "relevant_chapter_ids": [f"science_2_chapter_{i:02d}" for i in range(1, 11)],
        "expertise_topics": ["Heredity and evolution", "Life processes in living organisms", "Environmental management", "Towards green energy", "Animal classification", "Introduction to biotechnology"],
        "color": "#047857",
        "alt_color": "#10B981",
        "badge": "VIGYAN 2",
    },
    {
        "subject_id": "hindi",
        "persona_id": "hindi_tutor",
        "display_name": "साहित्य मित्र (Hindi Guide)",
        "persona_type": "general_tutor",
        "short_description": "हिंदी भाषा और साहित्य मार्गदर्शक - पाठ, कविताएँ, भावार्थ, व्याकरण और रचना कौशल का सरल अध्ययन।",
        "avatar_path": "/avatars/hindi/hindi_tutor.svg",
        "relevant_chapter_ids": [f"hindi_lesson_{i:02d}" for i in range(1, 23)] + ["hindi_vyakaran_01"],
        "expertise_topics": ["गद्य एवं पद्य पाठ", "कविता का सरल अर्थ एवं भावार्थ", "शब्दार्थ एवं मुहावरे", "व्याकरण एवं वाक्य रूपांतरण", "उपयोजित लेखन"],
        "color": "#C2410C",
        "alt_color": "#F97316",
        "badge": "हिंदी मित्र",
    },
    {
        "subject_id": "marathi",
        "persona_id": "marathi_tutor",
        "display_name": "मराठी भाषा मित्र (Marathi Guide)",
        "persona_type": "general_tutor",
        "short_description": "इयत्ता १० वी मराठी कुमारभारती मार्गदर्शक - पाठ, कविता, संतवाणी, भावार्थ, व्याकरण आणि उपयोजित लेखन।",
        "avatar_path": "/avatars/marathi/marathi_tutor.svg",
        "relevant_chapter_ids": [f"marathi_lesson_{i:02d}" for i in range(1, 25)] + ["marathi_upayojit_01"],
        "expertise_topics": ["गद्य व पद्य धडे", "संतवाणी व कविता भावार्थ", "शब्दार्थ व वाक्यप्रचार", "व्याकरण (समास, अलंकार, वृत्त)", "उपयोजित लेखन (पत्र, निबंध, बातमी)"],
        "color": "#BE123C",
        "alt_color": "#F43F5E",
        "badge": "मराठी मित्र",
    },
]

def make_svg(t):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200">
  <defs>
    <linearGradient id="bg_{t['persona_id']}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['alt_color']}" />
      <stop offset="100%" stop-color="{t['color']}" />
    </linearGradient>
    <filter id="shadow_{t['persona_id']}" x="-10%" y="-10%" width="120%" height="120%">
      <feDropShadow dx="0" dy="2" stdDeviation="3" flood-opacity="0.35"/>
    </filter>
  </defs>
  <circle cx="100" cy="100" r="96" fill="url(#bg_{t['persona_id']})" stroke="#FFFFFF" stroke-width="4" filter="url(#shadow_{t['persona_id']})"/>
  <circle cx="100" cy="100" r="91" fill="none" stroke="rgba(255,255,255,0.25)" stroke-width="1.5"/>
  
  <g id="illustration">
    <circle cx="100" cy="95" r="38" fill="#FDE68A" stroke="#F59E0B" stroke-width="2"/>
    <ellipse cx="100" cy="100" rx="26" ry="28" fill="#FDE68A"/>
    <circle cx="90" cy="95" r="2.5" fill="#1F2937"/>
    <circle cx="110" cy="95" r="2.5" fill="#1F2937"/>
    <path d="M92,108 Q100,115 108,108" stroke="#9A3412" stroke-width="2.5" fill="none"/>
    <path d="M60,150 C75,130 125,130 140,150 L150,185 L50,185 Z" fill="{t['color']}" stroke="#FFFFFF" stroke-width="2"/>
  </g>

  <g transform="translate(100, 180)">
    <rect x="-55" y="-12" width="110" height="20" rx="10" fill="#1E293B" stroke="{t['alt_color']}" stroke-width="1.5"/>
    <text x="0" y="2" text-anchor="middle" font-family="system-ui, -apple-system, sans-serif" font-size="9" font-weight="700" fill="#FDE68A" letter-spacing="0.5">{t['badge']}</text>
  </g>
</svg>'''

for t in tutors:
    p_id = t["persona_id"]
    sub_id = t["subject_id"]
    
    # 1. Write SVG avatar
    svg_rel = t["avatar_path"].lstrip("/")
    svg_dest = ROOT / "frontend" / "public" / svg_rel
    svg_dest.parent.mkdir(parents=True, exist_ok=True)
    svg_dest.write_text(make_svg(t), encoding="utf-8")
    print(f"Created avatar: {svg_dest}")
    
    # Profile JSON
    profile = {
        "persona_id": p_id,
        "display_name": t["display_name"],
        "subject_id": sub_id,
        "persona_type": t["persona_type"],
        "grade_scope": {"minimum": 5, "maximum": 10},
        "short_description": t["short_description"],
        "avatar_path": t["avatar_path"],
        "relevant_chapter_ids": t["relevant_chapter_ids"],
        "expertise_topics": t["expertise_topics"],
        "communication_style": {
            "tone": "Encouraging, clear, structured, and pedagogical",
            "first_person": True
        },
        "enabled": True
    }
    
    # 2. Write to subjects/{sub_id}/personas/{p_id}/profile.json
    subj_p_dir = ROOT / "subjects" / sub_id / "personas" / p_id
    subj_p_dir.mkdir(parents=True, exist_ok=True)
    (subj_p_dir / "profile.json").write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Created profile in {subj_p_dir}")
    
    # 3. Mirror to root personas/ if legacy or applicable
    legacy_sub = t.get("legacy_sub", sub_id)
    root_p_dir = ROOT / "personas" / legacy_sub / p_id
    root_p_dir.mkdir(parents=True, exist_ok=True)
    (root_p_dir / "profile.json").write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Mirrored profile in {root_p_dir}")

print("All General Tutors created successfully!")
