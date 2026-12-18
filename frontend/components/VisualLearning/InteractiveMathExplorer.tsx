"use client";

import React, { useState, useRef } from "react";
import { Sparkles, Sliders, CheckCircle2 } from "lucide-react";

interface MathDiagramData {
  a?: number;
  b?: number;
  c?: number;
  angle?: number;
  point_a?: { x?: number; y?: number; label?: string };
  point_b?: { x?: number; y?: number; label?: string };
  [key: string]: unknown;
}

interface InteractiveMathExplorerProps {
  type: string;
  initialData?: MathDiagramData;
}

export default function InteractiveMathExplorer({
  type,
  initialData = {},
}: InteractiveMathExplorerProps) {
  switch (type) {
    case "right_triangle":
      return <PythagorasExplorer initialData={initialData} />;
    case "coordinate_plane":
      return <CoordinatePlaneExplorer initialData={initialData} />;
    case "trig_triangle":
      return <TrigonometryExplorer initialData={initialData} />;
    case "circle":
      return <CircleTangentExplorer initialData={initialData} />;
    default:
      return <GenericInteractiveNotice type={type} />;
  }
}

/* ═══════════════════════════════════════════════════════════════
   1. Interactive Pythagoras Theorem Explorer
   ═══════════════════════════════════════════════════════════════ */
function PythagorasExplorer({ initialData }: { initialData: MathDiagramData }) {
  // Base (a) in grid units: 2 to 8
  // Height (b) in grid units: 2 to 7
  const [baseA, setBaseA] = useState<number>(initialData.a || 4);
  const [heightB, setHeightB] = useState<number>(initialData.b || 3);
  const [activeHandle, setActiveHandle] = useState<"A" | "B" | null>(null);

  const hypotenuse = Math.sqrt(baseA * baseA + heightB * heightB);
  const isTriple = Math.abs(hypotenuse - Math.round(hypotenuse)) < 0.001;

  // SVG Geometry coordinates
  // Corner C (right angle) is fixed at (60, 200)
  // Scale factor: 22 px per unit
  const originX = 60;
  const originY = 200;
  const scale = 22;

  const ptCx = originX;
  const ptCy = originY;

  // Vertex A is at (originX, originY - heightB * scale)
  const ptAx = originX;
  const ptAy = originY - heightB * scale;

  // Vertex B is at (originX + baseA * scale, originY)
  const ptBx = originX + baseA * scale;
  const ptBy = originY;

  const svgRef = useRef<SVGSVGElement | null>(null);

  const handlePointerDown = (handle: "A" | "B") => (e: React.PointerEvent) => {
    e.preventDefault();
    (e.target as Element).setPointerCapture(e.pointerId);
    setActiveHandle(handle);
  };

  const handlePointerMove = (e: React.PointerEvent) => {
    if (!activeHandle || !svgRef.current) return;
    const rect = svgRef.current.getBoundingClientRect();
    const clientX = e.clientX - rect.left;
    const clientY = e.clientY - rect.top;

    // Convert SVG view coordinates (viewBox 0 0 340 240)
    const svgX = (clientX / rect.width) * 340;
    const svgY = (clientY / rect.height) * 240;

    if (activeHandle === "B") {
      // Modifying base a
      const rawUnits = Math.round((svgX - originX) / scale);
      const clamped = Math.max(2, Math.min(10, rawUnits));
      setBaseA(clamped);
    } else if (activeHandle === "A") {
      // Modifying height b
      const rawUnits = Math.round((originY - svgY) / scale);
      const clamped = Math.max(2, Math.min(8, rawUnits));
      setHeightB(clamped);
    }
  };

  const handlePointerUp = (e: React.PointerEvent) => {
    if (activeHandle) {
      try {
        (e.target as Element).releasePointerCapture(e.pointerId);
      } catch {
        // Safe ignore
      }
      setActiveHandle(null);
    }
  };

  const setPreset = (a: number, b: number) => {
    setBaseA(a);
    setHeightB(b);
  };

  return (
    <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      {/* Controls Bar */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: "0.5rem",
          padding: "0.4rem 0.6rem",
          background: "#F8FAFC",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
          <Sparkles size={14} style={{ color: "#2563EB" }} />
          <span style={{ fontSize: "0.76rem", fontWeight: 700, color: "#1E293B" }}>
            Drag vertices A or B to experiment
          </span>
        </div>
        <div style={{ display: "flex", gap: "0.3rem" }}>
          <button
            onClick={() => setPreset(4, 3)}
            style={{
              padding: "0.2rem 0.45rem",
              fontSize: "0.7rem",
              fontWeight: 600,
              borderRadius: "5px",
              background: baseA === 4 && heightB === 3 ? "#DBEAFE" : "#FFFFFF",
              border: "1px solid #CBD5E1",
              color: baseA === 4 && heightB === 3 ? "#1D4ED8" : "#475569",
              cursor: "pointer",
            }}
          >
            (3, 4, 5)
          </button>
          <button
            onClick={() => setPreset(8, 6)}
            style={{
              padding: "0.2rem 0.45rem",
              fontSize: "0.7rem",
              fontWeight: 600,
              borderRadius: "5px",
              background: baseA === 8 && heightB === 6 ? "#DBEAFE" : "#FFFFFF",
              border: "1px solid #CBD5E1",
              color: baseA === 8 && heightB === 6 ? "#1D4ED8" : "#475569",
              cursor: "pointer",
            }}
          >
            (6, 8, 10)
          </button>
          <button
            onClick={() => setPreset(5, 5)}
            style={{
              padding: "0.2rem 0.45rem",
              fontSize: "0.7rem",
              fontWeight: 600,
              borderRadius: "5px",
              background: baseA === 5 && heightB === 5 ? "#DBEAFE" : "#FFFFFF",
              border: "1px solid #CBD5E1",
              color: baseA === 5 && heightB === 5 ? "#1D4ED8" : "#475569",
              cursor: "pointer",
            }}
          >
            Isosceles (5, 5)
          </button>
        </div>
      </div>

      {/* Interactive SVG Canvas */}
      <svg
        ref={svgRef}
        viewBox="0 0 340 240"
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        style={{
          width: "100%",
          maxWidth: "360px",
          height: "auto",
          margin: "0 auto",
          touchAction: "none",
          userSelect: "none",
          background: "#FFFFFF",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
        }}
      >
        {/* Background Grid */}
        <defs>
          <pattern id="inter_grid_rt" width={scale} height={scale} patternUnits="userSpaceOnUse">
            <path d={`M ${scale} 0 L 0 0 0 ${scale}`} fill="none" stroke="#F1F5F9" strokeWidth="1" />
          </pattern>
        </defs>
        <rect width="340" height="240" fill="url(#inter_grid_rt)" />

        {/* Triangle Body */}
        <polygon
          points={`${ptAx},${ptAy} ${ptCx},${ptCy} ${ptBx},${ptBy}`}
          fill="#EFF6FF"
          stroke="#2563EB"
          strokeWidth="2.5"
          strokeLinejoin="round"
        />

        {/* Right Angle Marker at C */}
        <rect
          x={ptCx}
          y={ptCy - 16}
          width="16"
          height="16"
          fill="none"
          stroke="#2563EB"
          strokeWidth="1.8"
        />
        <circle cx={ptCx + 8} cy={ptCy - 8} r="1.5" fill="#2563EB" />

        {/* Vertex C (Fixed) */}
        <circle cx={ptCx} cy={ptCy} r="4.5" fill="#1D4ED8" />
        <text x={ptCx - 18} y={ptCy + 14} fontSize="12" fontWeight="bold" fill="#1E293B">
          C
        </text>

        {/* Vertex A (Draggable Height Handle) */}
        <g
          onPointerDown={handlePointerDown("A")}
          style={{ cursor: "ns-resize" }}
        >
          <circle
            cx={ptAx}
            cy={ptAy}
            r="11"
            fill={activeHandle === "A" ? "#F59E0B" : "#2563EB"}
            fillOpacity="0.25"
          />
          <circle cx={ptAx} cy={ptAy} r="6" fill="#1D4ED8" stroke="#FFFFFF" strokeWidth="2" />
          <text x={ptAx - 20} y={ptAy + 4} fontSize="13" fontWeight="bold" fill="#1D4ED8">
            A
          </text>
        </g>

        {/* Vertex B (Draggable Base Handle) */}
        <g
          onPointerDown={handlePointerDown("B")}
          style={{ cursor: "ew-resize" }}
        >
          <circle
            cx={ptBx}
            cy={ptBy}
            r="11"
            fill={activeHandle === "B" ? "#F59E0B" : "#2563EB"}
            fillOpacity="0.25"
          />
          <circle cx={ptBx} cy={ptBy} r="6" fill="#1D4ED8" stroke="#FFFFFF" strokeWidth="2" />
          <text x={ptBx + 8} y={ptBy + 4} fontSize="13" fontWeight="bold" fill="#1D4ED8">
            B
          </text>
        </g>

        {/* Dimension Labels */}
        {/* Height b label */}
        <text
          x={ptCx - 14}
          y={(ptCy + ptAy) / 2 + 4}
          textAnchor="end"
          fontSize="11"
          fontWeight="bold"
          fill="#2563EB"
        >
          b = {heightB}
        </text>

        {/* Base a label */}
        <text
          x={(ptCx + ptBx) / 2}
          y={ptCy + 16}
          textAnchor="middle"
          fontSize="11"
          fontWeight="bold"
          fill="#2563EB"
        >
          a = {baseA}
        </text>

        {/* Hypotenuse c label */}
        <text
          x={(ptAx + ptBx) / 2 + 12}
          y={(ptAy + ptBy) / 2 - 8}
          fontSize="11"
          fontWeight="bold"
          fill="#DC2626"
        >
          c = {hypotenuse.toFixed(2)}
        </text>

        {/* Drag hints */}
        <text x="170" y="230" textAnchor="middle" fontSize="10" fill="#94A3B8">
          ↕ Drag A vertically · ↔ Drag B horizontally
        </text>
      </svg>

      {/* Live Formula Computation Card */}
      <div
        style={{
          padding: "0.6rem 0.85rem",
          background: "#F8FAFC",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
          display: "flex",
          flexDirection: "column",
          gap: "0.35rem",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontSize: "0.78rem", fontWeight: 700, color: "#0F172A" }}>
            Pythagoras Formula Live Calculation:
          </span>
          {isTriple && (
            <span
              style={{
                fontSize: "0.68rem",
                fontWeight: 700,
                color: "#16A34A",
                background: "#DCFCE7",
                padding: "0.15rem 0.4rem",
                borderRadius: "4px",
              }}
            >
              Exact Pythagorean Triple!
            </span>
          )}
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr 1fr",
            gap: "0.5rem",
            fontSize: "0.76rem",
            textAlign: "center",
          }}
        >
          <div style={{ background: "#FFFFFF", padding: "0.35rem", borderRadius: "6px", border: "1px solid #CBD5E1" }}>
            <span style={{ color: "#475569" }}>a² (Base)</span>
            <div style={{ fontWeight: 700, color: "#1D4ED8" }}>{baseA}² = {baseA * baseA}</div>
          </div>
          <div style={{ background: "#FFFFFF", padding: "0.35rem", borderRadius: "6px", border: "1px solid #CBD5E1" }}>
            <span style={{ color: "#475569" }}>b² (Height)</span>
            <div style={{ fontWeight: 700, color: "#1D4ED8" }}>{heightB}² = {heightB * heightB}</div>
          </div>
          <div style={{ background: "#FFFFFF", padding: "0.35rem", borderRadius: "6px", border: "1px solid #CBD5E1" }}>
            <span style={{ color: "#475569" }}>c² = a² + b²</span>
            <div style={{ fontWeight: 700, color: "#DC2626" }}>
              {baseA * baseA + heightB * heightB}
            </div>
          </div>
        </div>

        <div style={{ fontSize: "0.74rem", color: "#334155", textAlign: "center", marginTop: "0.15rem" }}>
          Hypotenuse <strong>c</strong> = √({baseA * baseA} + {heightB * heightB}) = √{baseA * baseA + heightB * heightB} ={" "}
          <strong style={{ color: "#DC2626" }}>{hypotenuse.toFixed(3)}</strong>
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════
   2. Interactive Coordinate Plane Explorer (Distance Formula)
   ═══════════════════════════════════════════════════════════════ */
function CoordinatePlaneExplorer({ initialData }: { initialData: MathDiagramData }) {
  const [p1, setP1] = useState<{ x: number; y: number }>({
    x: initialData.point_a?.x ?? 2,
    y: initialData.point_a?.y ?? 3,
  });
  const [p2, setP2] = useState<{ x: number; y: number }>({
    x: initialData.point_b?.x ?? 7,
    y: initialData.point_b?.y ?? 6,
  });
  const [activePt, setActivePt] = useState<"A" | "B" | null>(null);

  const deltaX = p2.x - p1.x;
  const deltaY = p2.y - p1.y;
  const distance = Math.sqrt(deltaX * deltaX + deltaY * deltaY);

  const originX = 50;
  const originY = 190;
  const scale = 25; // 25 px per coordinate unit

  const toSvgX = (val: number) => originX + val * scale;
  const toSvgY = (val: number) => originY - val * scale;

  const svgRef = useRef<SVGSVGElement | null>(null);

  const handlePointerDown = (pt: "A" | "B") => (e: React.PointerEvent) => {
    e.preventDefault();
    (e.target as Element).setPointerCapture(e.pointerId);
    setActivePt(pt);
  };

  const handlePointerMove = (e: React.PointerEvent) => {
    if (!activePt || !svgRef.current) return;
    const rect = svgRef.current.getBoundingClientRect();
    const svgX = ((e.clientX - rect.left) / rect.width) * 340;
    const svgY = ((e.clientY - rect.top) / rect.height) * 230;

    const coordX = Math.max(0, Math.min(10, Math.round((svgX - originX) / scale)));
    const coordY = Math.max(0, Math.min(7, Math.round((originY - svgY) / scale)));

    if (activePt === "A") {
      setP1({ x: coordX, y: coordY });
    } else {
      setP2({ x: coordX, y: coordY });
    }
  };

  const handlePointerUp = (e: React.PointerEvent) => {
    if (activePt) {
      try {
        (e.target as Element).releasePointerCapture(e.pointerId);
      } catch {
        // Safe ignore
      }
      setActivePt(null);
    }
  };

  return (
    <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0.4rem 0.6rem",
          background: "#F8FAFC",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
        }}
      >
        <span style={{ fontSize: "0.76rem", fontWeight: 700, color: "#1E293B" }}>
          Drag Points A or B to calculate Euclidean distance live
        </span>
        <button
          onClick={() => {
            setP1({ x: 2, y: 3 });
            setP2({ x: 6, y: 6 });
          }}
          style={{
            padding: "0.2rem 0.45rem",
            fontSize: "0.7rem",
            fontWeight: 600,
            borderRadius: "5px",
            background: "#FFFFFF",
            border: "1px solid #CBD5E1",
            cursor: "pointer",
          }}
        >
          Reset Points
        </button>
      </div>

      <svg
        ref={svgRef}
        viewBox="0 0 340 230"
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        style={{
          width: "100%",
          maxWidth: "360px",
          height: "auto",
          margin: "0 auto",
          touchAction: "none",
          userSelect: "none",
          background: "#FFFFFF",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
        }}
      >
        {/* Grid lines */}
        <defs>
          <pattern id="inter_coord_grid" width={scale} height={scale} patternUnits="userSpaceOnUse">
            <path d={`M ${scale} 0 L 0 0 0 ${scale}`} fill="none" stroke="#F1F5F9" strokeWidth="1" />
          </pattern>
        </defs>
        <rect width="340" height="230" fill="url(#inter_coord_grid)" />

        {/* Axes */}
        <line x1={originX} y1="15" x2={originX} y2={originY + 15} stroke="#334155" strokeWidth="2.2" />
        <line x1="25" y1={originY} x2="320" y2={originY} stroke="#334155" strokeWidth="2.2" />

        <text x={originX - 12} y="22" fontSize="11" fontWeight="bold" fill="#334155">Y</text>
        <text x="315" y={originY + 14} fontSize="11" fontWeight="bold" fill="#334155">X</text>
        <text x={originX - 16} y={originY + 14} fontSize="10" fill="#64748B">0</text>

        {/* Right Triangle Dashed Legs (Δx and Δy) */}
        <line
          x1={toSvgX(p1.x)}
          y1={toSvgY(p1.y)}
          x2={toSvgX(p2.x)}
          y2={toSvgY(p1.y)}
          stroke="#94A3B8"
          strokeWidth="1.8"
          strokeDasharray="4,4"
        />
        <line
          x1={toSvgX(p2.x)}
          y1={toSvgY(p1.y)}
          x2={toSvgX(p2.x)}
          y2={toSvgY(p2.y)}
          stroke="#94A3B8"
          strokeWidth="1.8"
          strokeDasharray="4,4"
        />

        {/* Distance Line Segment */}
        <line
          x1={toSvgX(p1.x)}
          y1={toSvgY(p1.y)}
          x2={toSvgX(p2.x)}
          y2={toSvgY(p2.y)}
          stroke="#2563EB"
          strokeWidth="2.8"
        />

        {/* Point A */}
        <g onPointerDown={handlePointerDown("A")} style={{ cursor: "move" }}>
          <circle cx={toSvgX(p1.x)} cy={toSvgY(p1.y)} r="12" fill="#2563EB" fillOpacity="0.2" />
          <circle cx={toSvgX(p1.x)} cy={toSvgY(p1.y)} r="6" fill="#DC2626" stroke="#FFFFFF" strokeWidth="2" />
          <text
            x={toSvgX(p1.x) - 10}
            y={toSvgY(p1.y) - 10}
            fontSize="11"
            fontWeight="bold"
            fill="#1E293B"
          >
            A({p1.x}, {p1.y})
          </text>
        </g>

        {/* Point B */}
        <g onPointerDown={handlePointerDown("B")} style={{ cursor: "move" }}>
          <circle cx={toSvgX(p2.x)} cy={toSvgY(p2.y)} r="12" fill="#2563EB" fillOpacity="0.2" />
          <circle cx={toSvgX(p2.x)} cy={toSvgY(p2.y)} r="6" fill="#DC2626" stroke="#FFFFFF" strokeWidth="2" />
          <text
            x={toSvgX(p2.x) + 8}
            y={toSvgY(p2.y) - 10}
            fontSize="11"
            fontWeight="bold"
            fill="#1E293B"
          >
            B({p2.x}, {p2.y})
          </text>
        </g>
      </svg>

      {/* Live Distance Calculation Card */}
      <div
        style={{
          padding: "0.6rem 0.85rem",
          background: "#F8FAFC",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
          fontSize: "0.76rem",
          display: "flex",
          flexDirection: "column",
          gap: "0.3rem",
        }}
      >
        <div style={{ fontWeight: 700, color: "#0F172A" }}>
          Coordinate Distance Formula:
        </div>
        <div style={{ color: "#334155" }}>
          Δx = |{p2.x} - {p1.x}| = <strong>{Math.abs(deltaX)}</strong> &nbsp;·&nbsp;
          Δy = |{p2.y} - {p1.y}| = <strong>{Math.abs(deltaY)}</strong>
        </div>
        <div style={{ color: "#1D4ED8", fontWeight: 700 }}>
          d = √[({p2.x} - {p1.x})² + ({p2.y} - {p1.y})²] = √[{deltaX * deltaX} + {deltaY * deltaY}] ={" "}
          <span style={{ color: "#DC2626" }}>{distance.toFixed(3)} units</span>
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════
   3. Interactive Trigonometry Ratio Explorer
   ═══════════════════════════════════════════════════════════════ */
function TrigonometryExplorer({ initialData }: { initialData: MathDiagramData }) {
  const [angleDeg, setAngleDeg] = useState<number>(initialData.angle || 30);

  const rad = (angleDeg * Math.PI) / 180;
  const sinVal = Math.sin(rad);
  const cosVal = Math.cos(rad);
  const tanVal = Math.tan(rad);

  const hypotenuseLength = 160;
  const originX = 60;
  const originY = 170;

  const ptBx = originX;
  const ptBy = originY;

  const ptCx = originX + hypotenuseLength * cosVal;
  const ptCy = originY;

  const ptAx = originX;
  const ptAy = originY - hypotenuseLength * sinVal;

  return (
    <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      {/* Angle Slider Bar */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "0.75rem",
          padding: "0.45rem 0.65rem",
          background: "#F8FAFC",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
          <Sliders size={14} style={{ color: "#D97706" }} />
          <span style={{ fontSize: "0.78rem", fontWeight: 700, color: "#1E293B" }}>
            Angle θ = {angleDeg}°
          </span>
        </div>
        <input
          type="range"
          min="15"
          max="75"
          value={angleDeg}
          onChange={(e) => setAngleDeg(Number(e.target.value))}
          style={{ flex: 1, maxWidth: "160px", cursor: "pointer" }}
        />
        <div style={{ display: "flex", gap: "0.2rem" }}>
          {[30, 45, 60].map((deg) => (
            <button
              key={deg}
              onClick={() => setAngleDeg(deg)}
              style={{
                padding: "0.15rem 0.35rem",
                fontSize: "0.68rem",
                borderRadius: "4px",
                border: "1px solid #CBD5E1",
                background: angleDeg === deg ? "#FEF3C7" : "#FFFFFF",
                color: angleDeg === deg ? "#92400E" : "#475569",
                cursor: "pointer",
                fontWeight: 600,
              }}
            >
              {deg}°
            </button>
          ))}
        </div>
      </div>

      {/* SVG Canvas */}
      <svg
        viewBox="0 0 340 210"
        style={{
          width: "100%",
          maxWidth: "360px",
          height: "auto",
          margin: "0 auto",
          background: "#FFFFFF",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
        }}
      >
        {/* Triangle */}
        <polygon
          points={`${ptAx},${ptAy} ${ptBx},${ptBy} ${ptCx},${ptCy}`}
          fill="#FFFBEB"
          stroke="#D97706"
          strokeWidth="2.5"
          strokeLinejoin="round"
        />

        {/* Right angle marker at B */}
        <rect x={ptBx} y={ptBy - 14} width="14" height="14" fill="none" stroke="#D97706" strokeWidth="1.8" />

        {/* Angle Arc at C */}
        <path
          d={`M ${ptCx - 25},${ptCy} A 25,25 0 0,0 ${ptCx - 25 * cosVal},${ptCy - 25 * sinVal}`}
          fill="none"
          stroke="#DC2626"
          strokeWidth="2"
        />
        <text x={ptCx - 36} y={ptCy - 8} fontSize="12" fontWeight="bold" fill="#DC2626">
          {angleDeg}°
        </text>

        {/* Side Names */}
        <text x={ptBx - 8} y={(ptAy + ptBy) / 2} textAnchor="end" fontSize="11" fontWeight="bold" fill="#B45309">
          Opposite ({sinVal.toFixed(2)})
        </text>
        <text x={(ptBx + ptCx) / 2} y={ptBy + 15} textAnchor="middle" fontSize="11" fontWeight="bold" fill="#B45309">
          Adjacent ({cosVal.toFixed(2)})
        </text>
        <text
          x={(ptAx + ptCx) / 2 + 10}
          y={(ptAy + ptCy) / 2 - 8}
          fontSize="11"
          fontWeight="bold"
          fill="#DC2626"
        >
          Hyp = 1.00
        </text>
      </svg>

      {/* Live Ratio Cards */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr 1fr",
          gap: "0.5rem",
          fontSize: "0.76rem",
          textAlign: "center",
        }}
      >
        <div style={{ background: "#F0FDF4", padding: "0.4rem", borderRadius: "6px", border: "1px solid #BBF7D0" }}>
          <span style={{ color: "#166534", fontWeight: 600 }}>sin {angleDeg}° = Opp/Hyp</span>
          <div style={{ fontWeight: 800, color: "#15803D", fontSize: "0.85rem", marginTop: "0.15rem" }}>
            {sinVal.toFixed(4)}
          </div>
        </div>
        <div style={{ background: "#EFF6FF", padding: "0.4rem", borderRadius: "6px", border: "1px solid #BFDBFE" }}>
          <span style={{ color: "#1E40AF", fontWeight: 600 }}>cos {angleDeg}° = Adj/Hyp</span>
          <div style={{ fontWeight: 800, color: "#1D4ED8", fontSize: "0.85rem", marginTop: "0.15rem" }}>
            {cosVal.toFixed(4)}
          </div>
        </div>
        <div style={{ background: "#FFF7ED", padding: "0.4rem", borderRadius: "6px", border: "1px solid #FED7AA" }}>
          <span style={{ color: "#9A3412", fontWeight: 600 }}>tan {angleDeg}° = Opp/Adj</span>
          <div style={{ fontWeight: 800, color: "#C2410C", fontSize: "0.85rem", marginTop: "0.15rem" }}>
            {tanVal.toFixed(4)}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════
   4. Interactive Circle Tangent & Perpendicular Theorem Explorer
   ═══════════════════════════════════════════════════════════════ */
function CircleTangentExplorer({ initialData }: { initialData: MathDiagramData }) {
  const [tangentAngle, setTangentAngle] = useState<number>(initialData.angle || 90); // 90 deg = bottom of circle

  const centerX = 160;
  const centerY = 110;
  const radius = 60;

  const rad = (tangentAngle * Math.PI) / 180;
  const touchX = centerX + radius * Math.cos(rad);
  const touchY = centerY + radius * Math.sin(rad);

  // Tangent line is perpendicular to radius vector (direction [-sin(rad), cos(rad)])
  const tangentLen = 110;
  const tangX1 = touchX - tangentLen * -Math.sin(rad);
  const tangY1 = touchY - tangentLen * Math.cos(rad);
  const tangX2 = touchX + tangentLen * -Math.sin(rad);
  const tangY2 = touchY + tangentLen * Math.cos(rad);

  return (
    <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "0.5rem",
          padding: "0.45rem 0.65rem",
          background: "#F8FAFC",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
        }}
      >
        <span style={{ fontSize: "0.78rem", fontWeight: 700, color: "#1E293B" }}>
          Rotate Point of Contact P: {tangentAngle}°
        </span>
        <input
          type="range"
          min="0"
          max="360"
          value={tangentAngle}
          onChange={(e) => setTangentAngle(Number(e.target.value))}
          style={{ flex: 1, maxWidth: "160px", cursor: "pointer" }}
        />
      </div>

      <svg
        viewBox="0 0 320 220"
        style={{
          width: "100%",
          maxWidth: "340px",
          height: "auto",
          margin: "0 auto",
          background: "#FFFFFF",
          borderRadius: "8px",
          border: "1px solid #E2E8F0",
        }}
      >
        {/* Circle */}
        <circle cx={centerX} cy={centerY} r={radius} fill="#F8FAFC" stroke="#0284C7" strokeWidth="2.5" />
        <circle cx={centerX} cy={centerY} r="4" fill="#0369A1" />
        <text x={centerX - 12} y={centerY - 6} fontSize="12" fontWeight="bold" fill="#0369A1">
          O
        </text>

        {/* Radius Segment OP */}
        <line x1={centerX} y1={centerY} x2={touchX} y2={touchY} stroke="#0284C7" strokeWidth="2.2" strokeDasharray="3,3" />
        <circle cx={touchX} cy={touchY} r="5" fill="#DC2626" />
        <text x={touchX + 8} y={touchY + 4} fontSize="12" fontWeight="bold" fill="#DC2626">
          P
        </text>

        {/* Tangent Line */}
        <line x1={tangX1} y1={tangY1} x2={tangX2} y2={tangY2} stroke="#DC2626" strokeWidth="2.5" />

        {/* Theorem Note */}
        <text x="160" y="206" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#0F172A">
          Radius OP ⊥ Tangent at P (Angle is always 90°)
        </text>
      </svg>
    </div>
  );
}

function GenericInteractiveNotice({ type }: { type: string }) {
  return (
    <div style={{ padding: "1.2rem", textAlign: "center", color: "#64748B", fontSize: "0.82rem" }}>
      <CheckCircle2 size={22} style={{ color: "#3B82F6", margin: "0 auto 0.4rem" }} />
      <div style={{ fontWeight: 600 }}>Interactive Explorer for {type.replace(/_/g, " ")}</div>
      <div style={{ fontSize: "0.74rem", marginTop: "0.2rem" }}>
        Adjust properties to explore mathematical relationships dynamically.
      </div>
    </div>
  );
}
