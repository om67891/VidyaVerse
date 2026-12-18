"use client";

import React from "react";
import type { MathVisualization } from "@/types";
import { Compass, Info, CheckCircle2 } from "lucide-react";

interface MathDiagramRendererProps {
  visualization: MathVisualization;
}

interface DiagramPayloadData {
  a?: number;
  b?: number;
  c?: number;
  vertex_a?: string;
  vertex_b?: string;
  vertex_c?: string;
  point_a?: { x?: number; y?: number; label?: string };
  point_b?: { x?: number; y?: number; label?: string };
  shape?: string;
  [key: string]: unknown;
}

export default function MathDiagramRenderer({ visualization }: MathDiagramRendererProps) {
  if (!visualization || typeof visualization !== "object") {
    return null;
  }

  const { type, title, caption, data = {} } = visualization;

  return (
    <div
      style={{
        margin: "0.85rem 0",
        borderRadius: "14px",
        border: "1.5px solid #CBD5E1",
        background: "linear-gradient(145deg, #FFFFFF 0%, #F8FAFC 100%)",
        boxShadow: "0 4px 12px rgba(15, 23, 42, 0.05)",
        overflow: "hidden",
      }}
    >
      {/* Header */}
      <div
        style={{
          padding: "0.55rem 0.85rem",
          background: "#F1F5F9",
          borderBottom: "1px solid #E2E8F0",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "0.5rem",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}>
          <span
            style={{
              padding: "0.2rem 0.4rem",
              borderRadius: "6px",
              background: "#DBEAFE",
              color: "#1D4ED8",
              display: "flex",
              alignItems: "center",
            }}
          >
            <Compass size={14} />
          </span>
          <span style={{ fontSize: "0.82rem", fontWeight: 700, color: "#1E293B" }}>
            {title || "Mathematical Visualization"}
          </span>
        </div>
        <span
          style={{
            fontSize: "0.68rem",
            fontWeight: 600,
            color: "#475569",
            textTransform: "uppercase",
            letterSpacing: "0.04em",
          }}
        >
          {type?.replace(/_/g, " ")}
        </span>
      </div>

      {/* SVG Container */}
      <div
        style={{
          padding: "0.75rem",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          background: "#FFFFFF",
        }}
      >
        {renderDiagramSvg(type, data)}
      </div>

      {/* Caption & Formulas */}
      {caption && (
        <div
          style={{
            padding: "0.55rem 0.85rem",
            background: "#F8FAFC",
            borderTop: "1px solid #E2E8F0",
            fontSize: "0.78rem",
            color: "#334155",
            display: "flex",
            alignItems: "center",
            gap: "0.4rem",
          }}
        >
          <Info size={13} style={{ color: "#3B82F6", flexShrink: 0 }} />
          <span>{caption}</span>
        </div>
      )}
    </div>
  );
}

function renderDiagramSvg(type: string, data: DiagramPayloadData) {
  switch (type) {
    case "right_triangle":
      return renderRightTriangle(data);
    case "similar_triangles":
      return renderSimilarTriangles();
    case "circle":
      return renderCircleDiagram();
    case "coordinate_plane":
      return renderCoordinatePlane(data);
    case "trig_triangle":
      return renderTrigTriangle();
    case "mensuration":
      return renderMensurationFigure(data);
    default:
      return renderFallbackNotice(type);
  }
}

/* ── 1. Right Triangle (Pythagoras Theorem) ── */
function renderRightTriangle(data: DiagramPayloadData) {
  const a = data.a || 3;
  const b = data.b || 4;
  const c = data.c || 5;
  const vertexA = data.vertex_a || "A";
  const vertexB = data.vertex_b || "B";
  const vertexC = data.vertex_c || "C";

  return (
    <svg viewBox="0 0 320 220" style={{ width: "100%", maxWidth: "340px", height: "auto" }}>
      {/* Grid Pattern */}
      <defs>
        <pattern id="grid_rt" width="16" height="16" patternUnits="userSpaceOnUse">
          <path d="M 16 0 L 0 0 0 16" fill="none" stroke="#F1F5F9" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width="320" height="220" fill="url(#grid_rt)" rx="8" />

      {/* Triangle geometry: C is at right angle (50, 170) */}
      {/* A is at (50, 40), B is at (230, 170) */}
      <polygon
        points="50,40 50,170 230,170"
        fill="#EFF6FF"
        stroke="#2563EB"
        strokeWidth="2.5"
        strokeLinejoin="round"
      />

      {/* Right angle marker at C (50, 170) */}
      <rect x="50" y="152" width="18" height="18" fill="none" stroke="#2563EB" strokeWidth="2" />
      <circle cx="59" cy="161" r="1.5" fill="#2563EB" />

      {/* Vertices */}
      <circle cx="50" cy="40" r="4.5" fill="#1D4ED8" />
      <circle cx="50" cy="170" r="4.5" fill="#1D4ED8" />
      <circle cx="230" cy="170" r="4.5" fill="#1D4ED8" />

      {/* Vertex Labels */}
      <text x="44" y="30" fontSize="13" fontWeight="bold" fill="#1E293B">{vertexA}</text>
      <text x="32" y="180" fontSize="13" fontWeight="bold" fill="#1E293B">{vertexC}</text>
      <text x="240" y="178" fontSize="13" fontWeight="bold" fill="#1E293B">{vertexB}</text>

      {/* Side Labels */}
      <text x="26" y="110" fontSize="12" fontWeight="600" fill="#2563EB">b = {b}</text>
      <text x="135" y="190" fontSize="12" fontWeight="600" fill="#2563EB">a = {a}</text>
      <text x="148" y="98" fontSize="12" fontWeight="700" fill="#DC2626">c = {c} (Hypotenuse)</text>

      {/* Formula Pill Badge */}
      <g transform="translate(195, 45)">
        <rect x="0" y="0" width="115" height="34" rx="6" fill="#F8FAFC" stroke="#CBD5E1" strokeWidth="1" />
        <text x="57" y="21" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#0F172A">
          a² + b² = c²
        </text>
      </g>
    </svg>
  );
}

/* ── 2. Similar Triangles ── */
function renderSimilarTriangles() {
  return (
    <svg viewBox="0 0 340 180" style={{ width: "100%", maxWidth: "360px", height: "auto" }}>
      {/* Triangle 1: ABC */}
      <polygon points="30,140 80,35 130,140" fill="#F0FDF4" stroke="#16A34A" strokeWidth="2.2" strokeLinejoin="round" />
      <circle cx="30" cy="140" r="4" fill="#15803D" />
      <circle cx="80" cy="35" r="4" fill="#15803D" />
      <circle cx="130" cy="140" r="4" fill="#15803D" />
      <text x="20" y="152" fontSize="12" fontWeight="bold" fill="#1E293B">B</text>
      <text x="76" y="24" fontSize="12" fontWeight="bold" fill="#1E293B">A</text>
      <text x="136" y="152" fontSize="12" fontWeight="bold" fill="#1E293B">C</text>

      {/* Similarity Symbol */}
      <text x="165" y="95" fontSize="24" fontWeight="bold" fill="#64748B" textAnchor="middle">∼</text>

      {/* Triangle 2: PQR (Scaled 1.4x) */}
      <polygon points="195,140 255,20 315,140" fill="#EFF6FF" stroke="#2563EB" strokeWidth="2.2" strokeLinejoin="round" />
      <circle cx="195" cy="140" r="4" fill="#1D4ED8" />
      <circle cx="255" cy="20" r="4" fill="#1D4ED8" />
      <circle cx="315" cy="140" r="4" fill="#1D4ED8" />
      <text x="185" y="152" fontSize="12" fontWeight="bold" fill="#1E293B">Q</text>
      <text x="251" y="12" fontSize="12" fontWeight="bold" fill="#1E293B">P</text>
      <text x="322" y="152" fontSize="12" fontWeight="bold" fill="#1E293B">R</text>

      {/* Ratio note */}
      <text x="170" y="172" textAnchor="middle" fontSize="11" fontWeight="600" fill="#0F172A">
        AB/PQ = BC/QR = AC/PR
      </text>
    </svg>
  );
}

/* ── 3. Circle Geometry (Radius & Tangent) ── */
function renderCircleDiagram() {
  return (
    <svg viewBox="0 0 320 220" style={{ width: "100%", maxWidth: "340px", height: "auto" }}>
      {/* Circle center O (140, 110), radius = 60 */}
      <circle cx="140" cy="110" r="60" fill="#F8FAFC" stroke="#0284C7" strokeWidth="2.5" />
      <circle cx="140" cy="110" r="4" fill="#0369A1" />
      <text x="126" y="106" fontSize="12" fontWeight="bold" fill="#0369A1">O</text>

      {/* Tangent point P at (140, 170) */}
      <line x1="140" y1="110" x2="140" y2="170" stroke="#0284C7" strokeWidth="2" strokeDasharray="3,3" />
      <circle cx="140" cy="170" r="4" fill="#DC2626" />
      <text x="146" y="165" fontSize="11" fontWeight="bold" fill="#DC2626">P</text>
      <text x="146" y="140" fontSize="11" fontWeight="600" fill="#0284C7">r</text>

      {/* Tangent Line horizontal at y = 170 */}
      <line x1="30" y1="170" x2="270" y2="170" stroke="#DC2626" strokeWidth="2.5" />
      <text x="275" y="174" fontSize="11" fontWeight="bold" fill="#DC2626">Tangent</text>

      {/* Right angle mark at P */}
      <rect x="126" y="156" width="14" height="14" fill="none" stroke="#DC2626" strokeWidth="1.5" />

      {/* Chord AB */}
      <line x1="95" y1="70" x2="185" y2="70" stroke="#475569" strokeWidth="2" />
      <circle cx="95" cy="70" r="3.5" fill="#475569" />
      <circle cx="185" cy="70" r="3.5" fill="#475569" />
      <text x="82" y="68" fontSize="11" fontWeight="bold" fill="#334155">A</text>
      <text x="190" y="68" fontSize="11" fontWeight="bold" fill="#334155">B</text>
      <text x="140" y="62" textAnchor="middle" fontSize="10" fill="#475569">Chord</text>

      {/* Theorem Note */}
      <text x="160" y="206" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#0F172A">
        Radius ⊥ Tangent at Point of Contact (OP ⊥ Tangent)
      </text>
    </svg>
  );
}

/* ── 4. Coordinate Geometry Plane ── */
function renderCoordinatePlane(data: DiagramPayloadData) {
  const p1 = data.point_a || { x: 2, y: 3, label: "A(2, 3)" };
  const p2 = data.point_b || { x: 6, y: 7, label: "B(6, 7)" };

  return (
    <svg viewBox="0 0 320 220" style={{ width: "100%", maxWidth: "340px", height: "auto" }}>
      {/* Grid lines */}
      <defs>
        <pattern id="coord_grid" width="20" height="20" patternUnits="userSpaceOnUse">
          <path d="M 20 0 L 0 0 0 20" fill="none" stroke="#E2E8F0" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width="320" height="220" fill="url(#coord_grid)" rx="8" />

      {/* Axes: Origin at (50, 180) */}
      <line x1="50" y1="20" x2="50" y2="200" stroke="#334155" strokeWidth="2.2" />
      <line x1="30" y1="180" x2="300" y2="180" stroke="#334155" strokeWidth="2.2" />

      {/* Arrows */}
      <polygon points="50,15 46,25 54,25" fill="#334155" />
      <polygon points="305,180 295,176 295,184" fill="#334155" />
      <text x="38" y="26" fontSize="11" fontWeight="bold" fill="#334155">Y</text>
      <text x="295" y="196" fontSize="11" fontWeight="bold" fill="#334155">X</text>
      <text x="36" y="194" fontSize="11" fontWeight="bold" fill="#64748B">O(0,0)</text>

      {/* Points: A(2,3) -> px = 50 + 2*25 = 100, py = 180 - 3*18 = 126 */}
      {/* Points: B(6,7) -> px = 50 + 6*25 = 200, py = 180 - 7*18 = 54 */}
      <line x1="100" y1="126" x2="200" y2="54" stroke="#2563EB" strokeWidth="2.5" />
      <circle cx="100" cy="126" r="4.5" fill="#DC2626" />
      <circle cx="200" cy="54" r="4.5" fill="#DC2626" />

      <text x="80" y="146" fontSize="11" fontWeight="bold" fill="#1E293B">{p1.label || "A(2,3)"}</text>
      <text x="206" y="52" fontSize="11" fontWeight="bold" fill="#1E293B">{p2.label || "B(6,7)"}</text>

      {/* Distance Formula */}
      <g transform="translate(145, 12)">
        <rect x="0" y="0" width="165" height="26" rx="4" fill="#F1F5F9" stroke="#CBD5E1" strokeWidth="1" />
        <text x="82" y="17" textAnchor="middle" fontSize="10" fontWeight="bold" fill="#0F172A">
          d = √[(x₂-x₁)² + (y₂-y₁)²]
        </text>
      </g>
    </svg>
  );
}

/* ── 5. Trigonometric Right Triangle ── */
function renderTrigTriangle() {
  return (
    <svg viewBox="0 0 340 210" style={{ width: "100%", maxWidth: "360px", height: "auto" }}>
      {/* Right triangle: Right angle at B (60, 160) */}
      <polygon points="60,40 60,160 250,160" fill="#FEF3C7" stroke="#D97706" strokeWidth="2.5" strokeLinejoin="round" />
      <rect x="60" y="145" width="15" height="15" fill="none" stroke="#D97706" strokeWidth="2" />

      {/* Angle theta at C (250, 160) */}
      <path d="M 220,160 A 30,30 0 0,0 226,144" fill="none" stroke="#DC2626" strokeWidth="2" />
      <text x="210" y="154" fontSize="13" fontWeight="bold" fill="#DC2626">θ</text>

      {/* Labels */}
      <circle cx="60" cy="40" r="4" fill="#92400E" />
      <circle cx="60" cy="160" r="4" fill="#92400E" />
      <circle cx="250" cy="160" r="4" fill="#92400E" />
      <text x="52" y="32" fontSize="12" fontWeight="bold" fill="#1E293B">A</text>
      <text x="44" y="170" fontSize="12" fontWeight="bold" fill="#1E293B">B</text>
      <text x="258" y="165" fontSize="12" fontWeight="bold" fill="#1E293B">C</text>

      {/* Side Names relative to theta */}
      <text x="14" y="105" fontSize="11" fontWeight="bold" fill="#B45309">Opposite (AB)</text>
      <text x="125" y="180" fontSize="11" fontWeight="bold" fill="#B45309">Adjacent (BC)</text>
      <text x="160" y="90" fontSize="12" fontWeight="bold" fill="#DC2626">Hypotenuse (AC)</text>

      {/* Ratio Summary */}
      <text x="170" y="202" textAnchor="middle" fontSize="11" fontWeight="600" fill="#334155">
        sin θ = Opp / Hyp &nbsp;·&nbsp; cos θ = Adj / Hyp &nbsp;·&nbsp; tan θ = Opp / Adj
      </text>
    </svg>
  );
}

/* ── 6. Mensuration Solids (Cylinder, Cone, Cuboid) ── */
function renderMensurationFigure(data: DiagramPayloadData) {
  const shape = data.shape || "cylinder";

  if (shape === "cone") {
    return (
      <svg viewBox="0 0 320 200" style={{ width: "100%", maxWidth: "340px", height: "auto" }}>
        {/* Base ellipse */}
        <ellipse cx="160" cy="150" rx="60" ry="20" fill="#F1F5F9" stroke="#2563EB" strokeWidth="2" />
        {/* Apex to base lines */}
        <line x1="160" y1="40" x2="100" y2="150" stroke="#2563EB" strokeWidth="2.5" />
        <line x1="160" y1="40" x2="220" y2="150" stroke="#2563EB" strokeWidth="2.5" />
        {/* Height and radius axis */}
        <line x1="160" y1="40" x2="160" y2="150" stroke="#DC2626" strokeWidth="2" strokeDasharray="3,3" />
        <line x1="160" y1="150" x2="220" y2="150" stroke="#16A34A" strokeWidth="2" strokeDasharray="3,3" />
        <circle cx="160" cy="40" r="4" fill="#1E293B" />
        <circle cx="160" cy="150" r="3.5" fill="#1E293B" />
        {/* Labels */}
        <text x="146" y="95" fontSize="11" fontWeight="bold" fill="#DC2626">h</text>
        <text x="185" y="144" fontSize="11" fontWeight="bold" fill="#16A34A">r</text>
        <text x="195" y="90" fontSize="11" fontWeight="bold" fill="#2563EB">l (slant)</text>
        <text x="160" y="188" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#0F172A">
          Cone: V = ⅓πr²h &nbsp;·&nbsp; CSA = πrl &nbsp;·&nbsp; l = √(r² + h²)
        </text>
      </svg>
    );
  }

  // Default Cylinder
  return (
    <svg viewBox="0 0 320 210" style={{ width: "100%", maxWidth: "340px", height: "auto" }}>
      {/* Cylinder body */}
      <rect x="100" y="60" width="120" height="90" fill="#EFF6FF" />
      <line x1="100" y1="60" x2="100" y2="150" stroke="#2563EB" strokeWidth="2.5" />
      <line x1="220" y1="60" x2="220" y2="150" stroke="#2563EB" strokeWidth="2.5" />
      {/* Bottom ellipse */}
      <ellipse cx="160" cy="150" rx="60" ry="18" fill="#DBEAFE" stroke="#2563EB" strokeWidth="2.5" />
      {/* Top ellipse */}
      <ellipse cx="160" cy="60" rx="60" ry="18" fill="#EFF6FF" stroke="#2563EB" strokeWidth="2.5" />
      {/* Height axis */}
      <line x1="80" y1="60" x2="80" y2="150" stroke="#DC2626" strokeWidth="2" strokeDasharray="3,3" />
      <text x="68" y="110" fontSize="12" fontWeight="bold" fill="#DC2626">h</text>
      {/* Radius line on top base */}
      <line x1="160" y1="60" x2="220" y2="60" stroke="#16A34A" strokeWidth="2" />
      <circle cx="160" cy="60" r="3" fill="#1E293B" />
      <text x="185" y="54" fontSize="11" fontWeight="bold" fill="#16A34A">r</text>
      {/* Formula summary */}
      <text x="160" y="196" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#0F172A">
        Cylinder: V = πr²h &nbsp;·&nbsp; CSA = 2πrh &nbsp;·&nbsp; TSA = 2πr(r + h)
      </text>
    </svg>
  );
}

/* ── 7. Safe Fallback ── */
function renderFallbackNotice(type: string) {
  return (
    <div
      style={{
        padding: "1.5rem",
        textAlign: "center",
        color: "#64748B",
        fontSize: "0.85rem",
      }}
    >
      <CheckCircle2 size={24} style={{ color: "#3B82F6", margin: "0 auto 0.5rem" }} />
      <p style={{ fontWeight: 600 }}>Geometric Concept: {type?.replace(/_/g, " ")}</p>
      <p style={{ fontSize: "0.75rem", marginTop: "0.25rem" }}>
        Step-by-step formula and mathematical reasoning provided in text above.
      </p>
    </div>
  );
}
