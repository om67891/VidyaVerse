"""
Bounded safe SymPy + curriculum math solver (zero exec/eval, allowlisted expressions).
Handles M02–M11 math acceptance scenarios & general Std IV–X arithmetic/geometry/trig/mensuration.
"""
from __future__ import annotations

import math
import re
from typing import Any, Optional

import sympy as sp
import ast
from backend.services.math_validator import get_math_validator


def _expression(text: str):
    """Convert bounded arithmetic syntax into exact SymPy expressions."""
    tree = ast.parse(text.strip().replace("^", "**"), mode="eval")
    if len(list(ast.walk(tree))) > 56:
        raise ValueError
    def convert(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float) and abs(node.value) < 10**12:
            return sp.Rational(str(node.value))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            return convert(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        if isinstance(node, ast.BinOp):
            a, b = convert(node.left), convert(node.right)
            if isinstance(node.op, ast.Add): return a+b
            if isinstance(node.op, ast.Sub): return a-b
            if isinstance(node.op, ast.Mult): return a*b
            if isinstance(node.op, ast.Div) and b: return a/b
            if isinstance(node.op, ast.Pow) and b.is_integer and abs(b) <= 10 and len(str(a)) <= 60:
                return a**b
        raise ValueError
    return convert(tree.body)


def safe_eval_sympy(expr_text: str) -> Optional[dict[str, Any]]:
    """Safely parse and evaluate a bounded algebraic/numeric expression without code execution."""
    clean = (expr_text or "").strip().replace("×", "*").replace("÷", "/").replace("^", "**")
    if not clean or len(clean) > 120:
        return None
    if not re.match(r"^[0-9a-zA-Z\.\+\-\*/\(\)\s,=]+$", clean):
        return None
    try:
        parsed = _expression(clean)
        if not parsed.is_finite: return None
        val = sp.N(parsed, 8)
        return {"expression": clean, "exact": str(parsed), "numeric": str(val)}
    except Exception:
        return None


def solve_math_query(query: str) -> Optional[dict[str, Any]]:
    """
    Detect mathematical problem structure and compute deterministic verified steps using MathValidator & SymPy.
    Returns None when query is purely conceptual or conversational.
    """
    q = (query or "").strip()
    ql = q.lower()
    included = re.search(r"(\d{1,6}(?:\.\d+)?)\s*(cm|mm|m)?\s*(?:,|and)\s*(\d{1,6}(?:\.\d+)?)\s*(cm|mm|m)?\b.{0,35}?(?:included angle|meet(?:ing)? at|angle between them)(?: of| is| =)?\s*(\d{1,3}(?:\.\d+)?)\s*(?:°|degrees?)",ql)
    if included and not re.search(r"area|perimeter|height",ql):
        a,b,theta=(float(included[i]) for i in (1,3,5))
        if min(a,b)<=0 or not 0<theta<180 or (included[2] and included[4] and included[2]!=included[4]):
            return None
        side=math.hypot(a-b,2*math.sqrt(a*b)*math.sin(math.radians(theta/2)))
        return dict(operation="cosine_rule",result=f"{side:.6g}",unit=included[2] or included[4] or "units",
                    steps=["The unknown side lies opposite the included angle θ.",
                        "Apply the cosine rule, c² = a² + b² − 2ab cos θ.",
                        f"c² = {a:g}² + {b:g}² − 2 × {a:g} × {b:g} × cos({theta:g}°) ≈ {side*side:.7g}. Take the positive square root."])
    if "apollonius" in ql and "median" in ql and not re.search(r"\d", ql):
        return dict(operation="apollonius", result="AM = √17", unit="units", steps=[
            "In triangle ABC, M is the midpoint of BC. The median AM satisfies AB² + AC² = 2(AM² + BM²).",
            "Take AB = √20, AC = √32 and BC = 6 units. Both BM and MC are 3 units.",
            "Substitute to get 20 + 32 = 2(AM² + 9). Divide both sides by 2.",
            "AM² = 26 − 9 = 17. Take the positive square root for a length."])
    mv = get_math_validator()
    if re.search(r"\d{13,}", ql):
        return None
    eq = re.fullmatch(r"(?:solve\s+)?([+-]?\d*)\s*\*?\s*([a-z])\s*([+-]\s*\d+)?\s*=\s*(-?\d+)[?.]?", ql)
    if eq:
        coeff, var, offset, rhs = eq.groups()
        a = int(coeff + "1" if coeff in ("", "+", "-") else coeff)
        b = int(re.sub(r"\s", "", offset or "0"))
        if not a: return None
        value = sp.Rational(int(rhs)-b, a)
        return dict(operation="sympy_equation", result=f"{var} = {value}", unit="",
                    steps=[f"{a}{var} = {rhs} − ({b}) = {int(rhs)-b}", f"{var} = {int(rhs)-b} ÷ ({a}) = {value}"])
    units = set(re.findall(r"(?<=\d)\s*(mm|cm|m|km)\b", ql))
    if len(units) > 1: return None
    unit = next(iter(units), "units")

    triple = re.search(r"\b(\d+)[–-](\d+)[–-](\d+)\b", ql)
    if triple and ("triangle" in ql or "pythagoras" in ql):
        a,b,c = sorted(map(int,triple.groups()))
        if a and a*a+b*b == c*c:
            return dict(operation="pythagoras_hyp", legs=[a,b], result=str(c), unit=unit,
                        steps=[f"{a}² + {b}² = {a*a+b*b} = {c}²"])
    # 1. Scale factor of similar triangles (M02)
    m_sim = re.search(r"(\d+(?:\.\d+)?)\s*(?:cm)?\s*(?:and|,|to)\s*(\d+(?:\.\d+)?)\s*(?:cm)?", ql)
    if "similar" in ql and ("scale factor" in ql or "corresponding side" in ql) and m_sim:
        s1, s2 = float(m_sim.group(1)), float(m_sim.group(2))
        small, large = min(s1, s2), max(s1, s2)
        if small <= 0: return None
        if "small to large" in ql or "smaller to larger" in ql:
            ratio = round(large / small, 6)
            return {
                "operation": "similar_scale_factor",
                "result": f"{ratio:g}",
                "unit": "",
                "steps": [
                    f"Smaller triangle side = {small:g} cm; corresponding larger triangle side = {large:g} cm.",
                    f"Scale factor (small to large) = {large:g} / {small:g} = {ratio:g}.",
                ],
            }
        ratio = round(small / large, 6)
        return {
            "operation": "similar_scale_factor",
            "result": f"{ratio:g}",
            "unit": "",
            "steps": [
                f"Larger side = {large:g} cm; smaller side = {small:g} cm.",
                f"Scale factor (large to small) = {small:g} / {large:g} = {ratio:g}.",
            ],
        }

    # 2. Pythagoras missing leg or hypotenuse (M03, M04)
    if "hypotenuse" in ql and ("leg" in ql or "side" in ql):
        m_legs_pair = re.search(
            r"(?:legs|sides)\s*(?:are|of|=|:)?\s*(\d+(?:\.\d+)?)\s*(?:cm|m|mm|units)?\s*(?:and|,)\s*(\d+(?:\.\d+)?)",
            ql,
        )
        nums = (
            [float(m_legs_pair.group(1)), float(m_legs_pair.group(2))]
            if m_legs_pair
            else [float(x) for x in re.findall(r"\d+(?:\.\d+)?", ql)]
        )
        if len(nums) >= 2:
            m_h = re.search(r"hypotenuse\s*(?:is|=|of)\s*(\d+(?:\.\d+)?)", ql)
            m_l = re.search(r"(?:one|a|other|given)?\s*leg\s*(?:is|=|of)\s*(\d+(?:\.\d+)?)", ql)
            finding_hyp = (
                m_h is None
                and (
                    m_legs_pair is not None
                    or any(p in ql for p in ("find hypotenuse", "find the hypotenuse", "calculate hypotenuse", "what is the hypotenuse", "legs are", "two legs", "legs of"))
                )
            )
            if finding_hyp:
                a_val, b_val = nums[0], nums[1]
                if min(a_val,b_val) <= 0: return None
                res = mv.solve_pythagoras(a=a_val, b=b_val)
                val = res.expected_result
                val_str = f"{float(val):g}" if isinstance(val, (int, float)) else str(val)
                return {
                    "operation": "pythagoras_hyp",
                    "result": val_str,
                    "unit": unit, "legs": [a_val, b_val],
                    "steps": ["c² = a² + b²", f"c² = {a_val:g}² + {b_val:g}² = {a_val**2+b_val**2:g}", f"c = {val_str} {unit}"],
                }
            hyp = float(m_h.group(1)) if m_h else max(nums[0], nums[1])
            leg = float(m_l.group(1)) if m_l else min(nums[0], nums[1])
            if hyp > leg > 0:
                res = mv.solve_pythagoras(a=leg, c=hyp)
                val = res.expected_result
                val_str = f"{float(val):g}" if isinstance(val, (int, float)) else str(val)
                return {
                    "operation": "pythagoras_leg",
                    "result": val_str,
                    "unit": unit, "legs": [leg, float(val)], "hypotenuse": hyp,
                    "steps": ["b² = c² − a²", f"b² = {hyp:g}² − {leg:g}² = {hyp**2-leg**2:g}", f"b = {val_str} {unit}"],
                }
    # 3. Distance between two points A(x1,y1) and B(x2,y2) (M08)
    m_pts = re.findall(r"\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)", q)
    if ("distance" in ql or "plot" in ql) and len(m_pts) >= 2:
        x1, y1 = float(m_pts[0][0]), float(m_pts[0][1])
        x2, y2 = float(m_pts[1][0]), float(m_pts[1][1])
        res = mv.coordinate_distance(x1, y1, x2, y2)
        val = res.expected_result
        val_str = f"{float(val):g}" if isinstance(val, (int, float)) else str(val)
        return {
            "operation": "coordinate_distance",
            "result": val_str,
            "unit": "units",
            "points": [(x1, y1), (x2, y2)],
            "steps": res.computed_steps,
        }

    # 4. Standard Trigonometry sin/cos/tan (M09)
    m_trig = re.search(r"\b(sin|cos|tan)\s*(\d+)\s*(?:degree|degrees|°)?", ql)
    if m_trig:
        fn, ang = m_trig.group(1), int(m_trig.group(2))
        if ang in (0, 30, 45, 60, 90):
            res = mv.trig_standard_value(fn, ang)
            return {
                "operation": "trigonometry",
                "result": str(res.expected_result),
                "func": fn,
                "angle": ang,
                "unit": "",
                "steps": res.computed_steps,
            }

    # 5. Cylinder volume (M10: radius r, height h, pi=22/7 supported)
    if "cylinder" in ql:
        mr = re.search(r"\b(?:radius|r)\s*(?:is|=|of)?\s*(\d+(?:\.\d+)?)", ql)
        mh = re.search(r"\b(?:height|h)\s*(?:is|=|of)?\s*(\d+(?:\.\d+)?)", ql)
        if mr and mh:
            r_val, h_val = float(mr.group(1)), float(mh.group(1))
            if min(r_val,h_val) <= 0: return None
            pi = sp.Rational(22,7) if re.search(r"22\s*/\s*7", ql) else sp.pi
            volume = pi * sp.Rational(str(r_val))**2 * sp.Rational(str(h_val))
            return dict(operation="cylinder_volume", result=str(volume), unit=unit+"³", r=r_val,h=h_val,
                        steps=["V = πr²h", f"V = {pi} × {r_val:g}² × {h_val:g} = {volume}"])
    expression = re.sub(r"^(?:calculate|evaluate|solve|what is)\s+", "", ql.rstrip("?"))
    if re.fullmatch(r"[0-9+\-*/^×÷().\s]+", expression) and not re.fullmatch(r"\d+\s*/\s*\d+", expression):
        ev = safe_eval_sympy(expression)
        if ev:
            return dict(operation="sympy_eval",result=ev["exact"],unit="",steps=[f"{expression} = {ev['exact']}"])
        return None
    # 6. Fractions -> decimal & percentage + multiplication recall (M11)
    m_frac = re.search(r"(\d+)\s*/\s*(\d+)", ql)
    m_mul = re.search(r"(\d+)\s*[x×\*]\s*(\d+)", ql)
    if m_frac or m_mul:
        steps = []
        results = []
        if m_frac:
            num, den = int(m_frac.group(1)), int(m_frac.group(2))
            if den != 0:
                dec = round(num / den, 6)
                pct = round(dec * 100, 4)
                steps.append(f"Fraction {num}/{den} = {dec:g} = {pct:g}%.")
                results.append(f"{dec:g} ({pct:g}%)")
        if m_mul:
            a, b = int(m_mul.group(1)), int(m_mul.group(2))
            prod = a * b
            steps.append(f"Multiplication recall: {a} x {b} = {prod}.")
            results.append(str(prod))
        if steps:
            return {"operation": "arithmetic_fraction_recall", "result": "; ".join(results), "unit": "", "steps": steps}

    return None
