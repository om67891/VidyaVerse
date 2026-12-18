"use client";

import React, { useState } from "react";
import type { ResponseBlock } from "@/types/contracts";

function AngleSvg({ degrees: initial, classification: original }: { degrees: number; classification: string }) {
  const [degrees,setDegrees]=useState(initial);
  const classification=degrees===initial?original:degrees===0?"Zero":degrees===360?"Full turn":degrees<90?"Acute":degrees===90?"Right":degrees<180?"Obtuse":degrees===180?"Straight":"Reflex";
  const rad = (degrees * Math.PI) / 180;
  const cx = 60;
  const cy = 66;
  const r = 55;
  const x2 = cx + r * Math.cos(rad);
  const y2 = cy - r * Math.sin(rad);
  const arcR = 20;
  const ax2 = cx + arcR * Math.cos(rad);
  const ay2 = cy - arcR * Math.sin(rad);
  const largeArc = degrees > 180 ? 1 : 0;

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-3 flex flex-col items-center">
      <svg width="150" height="115" viewBox="0 0 150 130" role="img" aria-label={`${degrees} degree ${classification}`}>
        <line x1={cx} y1={cy} x2={cx + r} y2={cy} stroke="#1e293b" strokeWidth="2.5" strokeLinecap="round" />
        <line x1={cx} y1={cy} x2={x2} y2={y2} stroke="#2563eb" strokeWidth="2.5" strokeLinecap="round" />
        {degrees === 90 ? (
          <path d={`M ${cx + 14} ${cy} L ${cx + 14} ${cy - 14} L ${cx} ${cy - 14}`} fill="none" stroke="#f59e0b" strokeWidth="2" />
        ) : (
          <path d={`M ${cx + arcR} ${cy} A ${arcR} ${arcR} 0 ${largeArc} 0 ${ax2} ${ay2}`} fill="none" stroke="#f59e0b" strokeWidth="2" />
        )}
        <circle cx={cx} cy={cy} r="3" fill="#0f172a" />
        <text x={cx + 16} y={cy - 18} fontSize="11" fontWeight="bold" fill="#1d4ed8">
          {degrees}°
        </text>
      </svg>
      <span className="text-xs font-semibold text-slate-800">{degrees}° — {classification}</span>
      <input className="mt-3 w-full accent-indigo-600" type="range" aria-label={"Explore angle starting at "+initial+" degrees"} min={0} max={360} value={degrees} onChange={e=>setDegrees(Number(e.target.value))}/>
      <button className="text-indigo-700 text-xs font-medium py-2 underline" onClick={()=>setDegrees(initial)}>Reset to {initial}°</button>
    </div>
  );
}

function RightTriangleSvg({ base, height, hypotenuse, unit }: { base: number; height: number; hypotenuse: number; unit: string }) {
  const scale = Math.min(155/base, 96/height);
  const w = base*scale, h = height*scale;
  if (![base,height,hypotenuse].every(n=>Number.isFinite(n)&&n>0) || Math.abs(Math.hypot(base,height)-hypotenuse)>0.001*hypotenuse) return <p>Check the triangle measurements.</p>;
  return (
    <svg width="250" viewBox="0 0 250 160" role="img" aria-label={"Right triangle sides "+[height,base,hypotenuse].join(", ")+" "+unit}>
      <polygon points={["45,130", (45+w)+",130","45,"+(130-h)].join(" ")} fill="#e0e7ff" stroke="#4338ca" strokeWidth="2"/>
      <path d="M45 119 h11 v11" stroke="#c2410c" fill="none"/>
      <g fontSize="12" textAnchor="middle" fill="#172554">
        <text x={45+w/2} y="149">{base} {unit}</text>
        <text x="21" y={130-h/2}>{height} {unit}</text>
        <text x={75+w/2} y={117-h/2} fontWeight="bold">{hypotenuse} {unit}</text>
      </g>
    </svg>
  );
}

function CoordinatePlotSvg({ points, distance }: { points: Array<{ label: string; x: number; y: number }>; distance?: string }) {
  const scale = 18;
  const ox = 35;
  const oy = 145;
  const mapX = (x: number) => ox + x * scale;
  const mapY = (y: number) => oy - y * scale;
  const p1 = points[0] || { label: "A", x: 1, y: 2 };
  const p2 = points[1] || { label: "B", x: 4, y: 6 };

  return (
    <svg width="240" height="175" viewBox="0 0 240 175" className="bg-white border border-slate-200 rounded-xl p-2" role="img" aria-label="Coordinate plane plot">
      {[0, 1, 2, 3, 4, 5, 6, 7].map((n) => (
        <g key={n}>
          <line x1={mapX(n)} y1={15} x2={mapX(n)} y2={oy} stroke="#e2e8f0" strokeWidth="1" />
          <line x1={ox} y1={mapY(n)} x2={220} y2={mapY(n)} stroke="#e2e8f0" strokeWidth="1" />
        </g>
      ))}
      <line x1={ox} y1={15} x2={ox} y2={oy + 10} stroke="#334155" strokeWidth="2" />
      <line x1={ox - 10} y1={oy} x2={220} y2={oy} stroke="#334155" strokeWidth="2" />
      <line x1={mapX(p1.x)} y1={mapY(p1.y)} x2={mapX(p2.x)} y2={mapY(p2.y)} stroke="#2563eb" strokeWidth="2.5" strokeDasharray="4 2" />
      {[p1, p2].map((pt) => (
        <g key={pt.label}>
          <circle cx={mapX(pt.x)} cy={mapY(pt.y)} r="4.5" fill="#dc2626" />
          <text x={mapX(pt.x) + 6} y={mapY(pt.y) - 6} fontSize="11" fontWeight="bold" fill="#0f172a">
            {pt.label}({pt.x},{pt.y})
          </text>
        </g>
      ))}
      {distance && (
        <text x="128" y="25" fontSize="11" fontWeight="bold" fill="#1d4ed8">
          d = {distance} units
        </text>
      )}
    </svg>
  );
}

function WeatherSimulatorWidget({ note }: { note?: string }) {
  const [tempC, setTempC] = useState(34);
  const [pressure,setPressure]=useState(1006);
  const windSpeed = Math.round(Math.abs(1018-pressure)*1.6);

  return (
    <div className="bg-sky-50/70 border border-sky-200 rounded-xl p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-bold uppercase tracking-wider text-sky-900">
          Wind, Temperature & Pressure Interactive Simulation
        </span>
        <span className="text-[11px] bg-white px-2 py-0.5 rounded border border-sky-200 text-sky-700 font-medium">
          Illustration · simulated data
        </span>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-center">
        <div className="bg-white rounded-lg p-2.5 border border-sky-100">
          <div className="text-[11px] text-slate-500">Surface Temperature</div>
          <div className="text-lg font-bold text-amber-700">{tempC} °C</div>
        </div>
        <div className="bg-white rounded-lg p-2.5 border border-sky-100">
          <div className="text-[11px] text-slate-500">Air Pressure</div>
          <div className="text-lg font-bold text-indigo-700">{pressure} hPa</div>
        </div>
        <div className="bg-white rounded-lg p-2.5 border border-sky-100">
          <div className="text-[11px] text-slate-500">Model wind speed</div>
          <div className="text-lg font-bold text-teal-700">{windSpeed} km/h</div>
        </div>
      </div>
      <div>
        <label htmlFor="temp-slider" className="block text-xs font-medium text-slate-700 mb-1">
          Adjust Solar Heating (15 °C – 45 °C):
        </label>
        <input
          id="temp-slider"
          type="range"
          min={15}
          max={45}
          value={tempC}
          onChange={(e) => {const t=Number(e.target.value);setTempC(t);setPressure(Math.round(1018-(t-20)*0.8))}}
          className="w-full accent-sky-600"
        />
      </div>
      <label className="block text-xs">Land pressure (990–1030 hPa)
        <input aria-label="Land pressure" type="range" min="990" max="1030" value={pressure} onChange={e=>setPressure(Number(e.target.value))} className="w-full"/>
      </label>
      <div className="grid grid-cols-3 text-xs text-center rounded-xl overflow-hidden">
        <span className="bg-sky-200 p-3">Sea<br/>1018 hPa</span>
        <span aria-live="polite" className="bg-white p-3 font-bold">{pressure===1018?"Calm":pressure<1018?"→ Onshore":"← Offshore"}</span>
        <span className="bg-lime-100 p-3">Land<br/>{pressure} hPa</span>
      </div>
      {note && <p className="text-xs text-slate-600">Wind moves from high to low pressure in this simplified model. Solar heating sets an example pressure. Adjust it to test a different gradient.</p>}
    </div>
  );
}

export default function DiagramBlockRenderer({ block }: { block: ResponseBlock }) {
  const p = block.payload || {};

  if (block.type === "math_steps") {
    const steps = Array.isArray(p.steps) ? (p.steps as string[]) : [];
    return (
      <div className="bg-blue-50/70 border border-blue-200 rounded-xl p-3.5 my-2 space-y-1.5">
        <div className="text-xs font-bold uppercase tracking-wider text-blue-900">
          {block.title || "Verified Mathematical Steps"}
        </div>
        <ol className="list-decimal list-inside text-xs text-slate-800 space-y-1">
          {steps.map((s, idx) => (
            <li key={idx}>{s}</li>
          ))}
        </ol>
        {p.result !== undefined && (
          <div className="text-xs font-bold text-blue-900 pt-1">
            Final Result: {String(p.result)} {String(p.unit || "")}
          </div>
        )}
      </div>
    );
  }

  if (block.type === "svg_diagram") {
    const kind = String(p.kind || "");
    if (kind === "angles" && Array.isArray(p.angles)) {
      return (
        <div className="my-2 space-y-2">
          <div className="text-xs font-bold text-slate-700">{block.title}</div>
          <div className="flex flex-wrap gap-3">
            {(p.angles as Array<{ degrees: number; classification: string }>).map((a, idx) => (
              <AngleSvg key={idx} degrees={a.degrees} classification={a.classification} />
            ))}
          </div>
        </div>
      );
    }
    if (kind === "right_triangle") {
      return (
        <div className="my-2 space-y-1">
          <div className="text-xs font-bold text-slate-700">{block.title}</div>
          <RightTriangleSvg
            base={Number(p.base)}
            height={Number(p.height)}
            hypotenuse={Number(p.hypotenuse)}
            unit={String(p.unit || "cm")}
          />
        </div>
      );
    }
    if (kind === "coordinate_plot") {
      return (
        <div className="my-2 space-y-1">
          <div className="text-xs font-bold text-slate-700">{block.title}</div>
          <CoordinatePlotSvg
            points={(p.points as Array<{ label: string; x: number; y: number }>) || []}
            distance={p.distance ? String(p.distance) : undefined}
          />
        </div>
      );
    }
    if (kind === "circle_tangent") {
      return (
        <div className="my-2 space-y-1">
          <div className="text-xs font-bold text-slate-700">{block.title}</div>
          <svg width="220" height="160" viewBox="0 0 220 160" className="bg-white border border-slate-200 rounded-xl p-2" role="img" aria-label="Circle with perpendicular tangent">
            <circle cx="110" cy="70" r="45" fill="#f8fafc" stroke="#2563eb" strokeWidth="2.5" />
            <circle cx="110" cy="70" r="3" fill="#0f172a" />
            <text x="115" y="68" fontSize="11" fontWeight="bold">O</text>
            <line x1="110" y1="70" x2="110" y2="115" stroke="#059669" strokeWidth="2.5" />
            <line x1="35" y1="115" x2="185" y2="115" stroke="#dc2626" strokeWidth="2.5" />
            <polyline points="110,104 121,104 121,115" fill="none" stroke="#f59e0b" strokeWidth="2" />
            <circle cx="110" cy="115" r="3.5" fill="#dc2626" />
            <text x="114" y="130" fontSize="11" fontWeight="bold">P (90°)</text>
          </svg>
          {typeof p.note === "string" && <p className="text-xs text-slate-600">{p.note}</p>}
        </div>
      );
    }
    if (kind === "median") return <figure className="p-3 bg-indigo-50 rounded-xl">
      <figcaption className="font-bold">{block.title}</figcaption>
      <svg viewBox="0 0 280 170" width="310" role="img" aria-label="AM joins vertex A to midpoint M of BC. Both halves of BC are three units.">
        <path d="M40 140 L100 20 L220 140 Z" fill="white" stroke="#312e81" strokeWidth="2"/>
        <path d="M100 20 L130 140" stroke="#b45309" strokeWidth="2" strokeDasharray="5 3"/>
        <g fontSize="12" fill="#172554"><text x="94" y="15">A</text><text x="26" y="145">B</text>
          <text x="125" y="155">M</text><text x="226" y="145">C</text><text x="80" y="155">3</text>
          <text x="170" y="155">3</text><text x="41" y="80">√20</text><text x="170" y="80">√32</text>
          <text x="95" y="96">√17</text></g>
      </svg>
      <p>AB² + AC² = 2(AM² + BM²)</p><p>20 + 32 = 2(17 + 9) = 52</p>
    </figure>;
    if (kind === "trig_triangle") {
      const angle=Number(p.angle);
      if (![0,30,45,60,90].includes(angle)) return <p>Angle unavailable.</p>;
      const rad=angle*Math.PI/180;
      const x=32+112*Math.cos(rad),y=138-112*Math.sin(rad);
      return <figure className="my-2 space-y-1">
        <figcaption className="text-xs font-bold">{String(p.func)} {angle}° = {String(p.value)}</figcaption>
        <svg width="235" viewBox="0 0 235 175" role="img" aria-label={"Unit radius at "+angle+" degrees"}>
          <path d="M32 26 A112 112 0 0 1 144 138" fill="none" stroke="#94a3b8"/>
          <path d="M32 14 V138 H165" fill="none" stroke="#475569"/>
          <polygon points={["32,138",x+",138",x+","+y].join(" ")} fill="#e0e7ff" stroke="#4338ca" strokeWidth="2"/>
          <text x={x+5} y={y-4} fontSize="12">{angle}°</text>
          <text x="32" y="157" fontSize="11">Adjacent ≈ {Math.cos(rad).toFixed(3)}</text>
          <text x="150" y="88" fontSize="11">Opposite</text>
          <text x="150" y="105" fontSize="11">≈ {Math.sin(rad).toFixed(3)}</text>
        </svg>
        <p className="text-xs">Radius = 1 unit</p>
      </figure>;
    }
    if (kind === "fraction_bar") {
      const num = Number(p.numerator);
      const den = Number(p.denominator);
      if(!Number.isInteger(num)||!Number.isInteger(den)||den<1||den>50||num<0||num>den)return <p>Invalid fraction.</p>;
      return (
        <div className="my-2 bg-white border border-slate-200 rounded-xl p-3 space-y-2">
          <div className="text-xs font-bold text-slate-800">{block.title}</div>
          <div className="grid grid-cols-4 gap-1 h-7">
            {Array.from({ length: den }).map((_, i) => (
              <div key={i} className={`rounded ${i < num ? "bg-amber-500" : "bg-slate-200"}`} />
            ))}
          </div>
          <p className="text-xs text-slate-700">
            {num}/{den} = {(num / den).toFixed(2)} = {Math.round((num / den) * 100)}%
          </p>
        </div>
      );
    }
  }

  if (block.type === "timeline" && Array.isArray(p.events)) {
    const events = p.events as Array<{ year: string; title: string; detail: string }>;
    return (
      <div className="my-2 bg-amber-50/70 border border-amber-200 rounded-xl p-3.5 space-y-2">
        <div className="text-xs font-bold uppercase tracking-wider text-amber-900">{block.title}</div>
        <ol className="space-y-2 border-l-2 border-amber-400 pl-3">
          {events.map((ev, idx) => (
            <li key={idx} className="text-xs">
              <span className="font-bold text-amber-900">{ev.year} — {ev.title}:</span>{" "}
              <span className="text-slate-700">{ev.detail}</span>
            </li>
          ))}
        </ol>
      </div>
    );
  }

  if (block.type === "family_tree" && Array.isArray(p.nodes)) {
    const nodes = p.nodes as Array<{ id: string; name: string; role: string; gen: number }>;
    return (
      <div className="my-2 bg-amber-50/60 border border-amber-200 rounded-xl p-3.5 space-y-2">
        <div className="text-xs font-bold uppercase tracking-wider text-amber-900">{block.title}</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {nodes.map((n, idx) => (
            <div key={n.id} className="bg-white border border-amber-200 rounded-lg px-3 py-2 text-xs">
              <div className="font-bold text-slate-900">
                {idx + 1}. {n.name}
              </div>
              <div className="text-slate-600">{n.role}</div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (block.type === "map_view") {
    if (String(p.kind || "") === "history_map" && Array.isArray(p.forts)) {
      const forts = p.forts as Array<{ id: string; name: string; year: string; x: number; y: number; note: string }>;
      return (
        <div className="my-2 bg-amber-50/70 border border-amber-200 rounded-xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-amber-900">{block.title}</span>
            <span className="text-[11px] bg-white px-2 py-0.5 rounded border border-amber-200 text-amber-800">Sahyadri Forts Schematic</span>
          </div>
          <svg width="260" height="170" viewBox="0 0 260 170" className="bg-amber-100/50 border border-amber-200 rounded-lg" role="img" aria-label="Historical forts map">
            <path d="M 30 15 Q 70 85 55 160" fill="none" stroke="#94a3b8" strokeWidth="3" strokeDasharray="4 3" />
            {forts.map((f) => (
              <g key={f.id}>
                <circle cx={f.x} cy={f.y} r="5.5" fill="#b45309" stroke="#fff" strokeWidth="1.5" />
                <text x={f.x + 8} y={f.y + 4} fontSize="10" fontWeight="bold" fill="#451a03">{f.name}</text>
              </g>
            ))}
          </svg>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-xs">
            {forts.map((f) => (
              <div key={f.id} className="bg-white border border-amber-100 rounded px-2.5 py-1.5">
                <strong className="text-amber-900">{f.name} ({f.year}):</strong> {f.note}
              </div>
            ))}
          </div>
        </div>
      );
    }
    return <WeatherSimulatorWidget note={typeof p.note === "string" ? p.note : undefined} />;
  }

  if (block.type === "science_diagram") {
    if (p.kind === "cell") return <figure className="bg-teal-50 p-4 rounded-xl">
      <figcaption className="font-bold">Animal cell · simplified, not to scale</figcaption>
      <svg viewBox="0 0 360 170" role="img" aria-label="Cell membrane surrounds cytoplasm containing a nucleus and mitochondria">
        <ellipse cx="112" cy="86" rx="98" ry="70" fill="#ccfbf1" stroke="#0f766e" strokeWidth="4"/>
        <circle cx="90" cy="78" r="29" fill="#a5b4fc" stroke="#4338ca" strokeWidth="2"/>
        <circle cx="84" cy="74" r="9" fill="#4338ca"/>
        <ellipse cx="137" cy="119" rx="22" ry="10" fill="#fdba74" stroke="#c2410c"/>
        <path d="M118 119l7 -5 6 10 6 -10 6 10 10 -6" stroke="#c2410c" fill="none"/>
        <path d="M146 20H228 M149 50H228 M105 80H228 M154 119H228" stroke="#334155"/>
        <g fontSize="12"><text x="234" y="24">Cell membrane</text><text x="234" y="54">Cytoplasm</text><text x="234" y="84">Nucleus</text><text x="234" y="123">Mitochondrion</text></g>
      </svg>
    </figure>;
    if (p.kind!=="periodic_table") return <p>Diagram unavailable for this topic.</p>;
    const sampleElements = [
      { z: 1, sym: "H", name: "Hydrogen", mass: "1.008" },
      { z: 6, sym: "C", name: "Carbon", mass: "12.01" },
      { z: 7, sym: "N", name: "Nitrogen", mass: "14.01" },
      { z: 8, sym: "O", name: "Oxygen", mass: "16.00" },
      { z: 11, sym: "Na", name: "Sodium", mass: "22.99" },
      { z: 12, sym: "Mg", name: "Magnesium", mass: "24.31" },
      { z: 17, sym: "Cl", name: "Chlorine", mass: "35.45" },
      { z: 26, sym: "Fe", name: "Iron", mass: "55.85" },
    ];
    return (
      <div className="my-2 bg-cyan-50/70 border border-cyan-200 rounded-xl p-3.5 space-y-2">
        <div className="text-xs font-bold uppercase tracking-wider text-cyan-900">{block.title || "Science Interactive Visual"}</div>
        <div className="grid grid-cols-4 sm:grid-cols-8 gap-1.5">
          {sampleElements.map((el) => (
            <div key={el.z} className="bg-white border border-cyan-200 rounded-lg p-1.5 text-center">
              <div className="text-[10px] text-slate-500">{el.z}</div>
              <div className="text-sm font-extrabold text-cyan-800">{el.sym}</div>
              <div className="text-[9px] text-slate-600 truncate">{el.name}</div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return null;
}
