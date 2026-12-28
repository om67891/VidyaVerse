"use client";
import { useState } from "react";

type VisualProps = {
  type: string;
  data: Record<string, unknown>;
  title: string;
};

/* Deterministic, zero-hallucination interactive SVG/React visuals for
   Standard IV Mathematics (Ch 1-2) and English (Ch 1-2). */
export default function SubjectVisuals({ type, data, title }: VisualProps) {
  switch (type) {
    case "math_place_value":
      return <PlaceValue data={data} title={title} />;
    case "math_expanded_form":
      return <ExpandedForm data={data} title={title} />;
    case "math_number_line":
      return <NumberLine data={data} title={title} />;
    case "math_bar_compare":
      return <BarCompare data={data} title={title} />;
    case "math_even_odd_trick":
      return <EvenOddTrick data={data} title={title} />;
    case "math_angles":
      return <AngleExplorer data={data} title={title} />;
    case "math_2d_shapes":
      return <Shapes2D data={data} title={title} />;
    case "math_3d_table":
      return <Shapes3DTable data={data} title={title} />;
    case "math_prism_pyramid":
      return <PrismPyramid data={data} title={title} />;
    case "math_concentric_circles":
      return <ConcentricCircles data={data} title={title} />;
    case "eng_theme_card":
      return <EngThemeCard data={data} title={title} />;
    case "eng_vocab_cards":
      return <EngVocabCards data={data} title={title} />;
    case "eng_rhyme_pairs":
      return <EngRhymePairs data={data} title={title} />;
    case "eng_grammar_bank":
      return <EngGrammarBank data={data} title={title} />;
    case "eng_comprehension":
      return <EngComprehension data={data} title={title} />;
    case "eng_colour_mix":
      return <EngColourMix data={data} title={title} />;
    default:
      return (
        <div className="sv-card">
          <span className="sv-badge">Interactive Lesson</span>
          <h2>{title}</h2>
        </div>
      );
  }
}

function PlaceValue({ data, title }: { data: Record<string, unknown>; title: string }) {
  const th = Number(data.thousands ?? 0);
  const h = Number(data.hundreds ?? 0);
  const t = Number(data.tens ?? 0);
  const u = Number(data.units ?? 0);
  const eq = String(data.equation ?? "");
  const highlight = data.highlight ? String(data.highlight) : null;
  const examples = Array.isArray(data.examples) ? (data.examples as string[]) : [];
  const cols = [
    { label: "Thousands", short: "Th", val: th, color: "#f59e0b" },
    { label: "Hundreds", short: "H", val: h, color: "#38bdf8" },
    { label: "Tens", short: "T", val: t, color: "#34d399" },
    { label: "Units", short: "U", val: u, color: "#a78bfa" },
  ];
  return (
    <div className="sv-card">
      <span className="sv-badge">Place Value Chart</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-grid-4">
        {cols.map((c) => (
          <div key={c.short} className="sv-pv-col" style={{ borderColor: c.color }}>
            <div className="sv-pv-head" style={{ background: c.color }}>{c.short} · {c.label}</div>
            <div className="sv-pv-digit" style={{ color: c.color }}>{c.val}</div>
            <div className="sv-pv-dots" aria-hidden="true">
              {Array.from({ length: Math.min(c.val, 9) }).map((_, k) => (
                <span key={k} style={{ background: c.color }} />
              ))}
              {c.val === 0 && <em className="sv-zero-note">0</em>}
            </div>
          </div>
        ))}
      </div>
      {eq && <div className="sv-eq">{eq}</div>}
      {highlight && <p className="sv-note">{highlight}</p>}
      {examples.length > 0 && (
        <div className="sv-chips">
          {examples.map((ex) => (
            <span key={ex} className="sv-chip">{ex}</span>
          ))}
        </div>
      )}
    </div>
  );
}

function ExpandedForm({ data, title }: { data: Record<string, unknown>; title: string }) {
  const num = Number(data.number ?? 0);
  const parts = (data.parts as { place: string; digit: number; value: number }[]) || [];
  const zeroEx = String(data.zero_example ?? "");
  return (
    <div className="sv-card">
      <span className="sv-badge">Expanded Form</span>
      <h2 className="sv-title">{title} · {num.toLocaleString("en-IN")}</h2>
      <div className="sv-eq-row">
        <span className="sv-big-num">{num.toLocaleString("en-IN")}</span>
        <span className="sv-op">=</span>
        {parts.map((p, idx) => (
          <span key={p.place} className="sv-part-wrap">
            <span className="sv-part">
              <small>{p.place} ({p.digit})</small>
              <strong>{p.value.toLocaleString("en-IN")}</strong>
            </span>
            {idx < parts.length - 1 && <span className="sv-op">+</span>}
          </span>
        ))}
      </div>
      {zeroEx && (
        <div className="sv-callout">
          <strong>Zero holds its place:</strong> {zeroEx}
        </div>
      )}
    </div>
  );
}

function NumberLine({ data, title }: { data: Record<string, unknown>; title: string }) {
  const min = Number(data.min ?? 0);
  const max = Number(data.max ?? 100);
  const step = Math.max(1, Number(data.step ?? 10));
  const points = (data.points as { value: number; label: string }[]) || [];
  const comparison = String(data.comparison ?? "");
  const span = Math.max(1, max - min);
  const ticks: number[] = [];
  for (let v = min; v <= max; v += step) ticks.push(v);
  const toX = (v: number) => 56 + ((v - min) / span) * 688;
  return (
    <div className="sv-card">
      <span className="sv-badge">Number Line Comparison</span>
      <h2 className="sv-title">{title}</h2>
      <svg viewBox="0 0 800 185" className="sv-svg" role="img" aria-label={title}>
        <line x1="40" y1="104" x2="760" y2="104" stroke="#94a3b8" strokeWidth="4" strokeLinecap="round" />
        <polygon points="758,96 778,104 758,112" fill="#94a3b8" />
        <polygon points="42,96 22,104 42,112" fill="#94a3b8" />
        {ticks.map((v) => {
          const x = toX(v);
          return (
            <g key={v}>
              <line x1={x} y1="94" x2={x} y2="114" stroke="#cbd5e1" strokeWidth="2" />
              <text x={x} y="140" textAnchor="middle" fill="#cbd5e1" fontSize="14">{v.toLocaleString("en-IN")}</text>
            </g>
          );
        })}
        {points.map((p, idx) => {
          const x = toX(p.value);
          const col = idx === 0 ? "#38bdf8" : "#f4bc66";
          return (
            <g key={p.value}>
              <circle cx={x} cy="104" r="10" fill={col} stroke="#0b1324" strokeWidth="3" />
              <rect x={x - 36} y={36 + idx * 0} width="72" height="30" rx="8" fill={col} />
              <text x={x} y="56" textAnchor="middle" fill="#0b1324" fontWeight="700" fontSize="15">{p.label}</text>
              <line x1={x} y1="66" x2={x} y2="93" stroke={col} strokeWidth="2" strokeDasharray="4 3" />
            </g>
          );
        })}
      </svg>
      {comparison && <div className="sv-eq">{comparison}</div>}
    </div>
  );
}

function BarCompare({ data, title }: { data: Record<string, unknown>; title: string }) {
  const unit = String(data.unit ?? "");
  const items = (data.items as { label: string; value: number }[]) || [];
  const maxVal = Math.max(1, ...items.map((x) => x.value));
  const [selected, setSelected] = useState<string | null>(items[items.length - 1]?.label ?? null);
  return (
    <div className="sv-card">
      <span className="sv-badge">Interactive Comparison</span>
      <h2 className="sv-title">{String(data.title ?? title)}</h2>
      <div className="sv-bars">
        {items.map((it) => {
          const pct = Math.round((it.value / maxVal) * 100);
          const active = selected === it.label;
          return (
            <button
              type="button"
              key={it.label}
              className={"sv-bar-row " + (active ? "active" : "")}
              onClick={() => setSelected(it.label)}
            >
              <span className="sv-bar-label">{it.label}</span>
              <span className="sv-bar-track">
                <span className="sv-bar-fill" style={{ width: `${pct}%` }} />
              </span>
              <strong className="sv-bar-val">{it.value.toLocaleString("en-IN")} {unit}</strong>
            </button>
          );
        })}
      </div>
      {selected && (
        <p className="sv-note">
          Selected: <strong>{selected}</strong> — tap any peak to compare heights from lowest to highest.
        </p>
      )}
    </div>
  );
}

function EvenOddTrick({ data, title }: { data: Record<string, unknown>; title: string }) {
  const even = (data.even as number[]) || [];
  const odd = (data.odd as number[]) || [];
  const steps = (data.trick_steps as string[]) || [];
  const note = String(data.history_note ?? "");
  return (
    <div className="sv-card">
      <span className="sv-badge">Patterns &amp; History of Zero</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-grid-2">
        <div className="sv-panel">
          <h3>Even vs Odd</h3>
          <p><strong>Even:</strong> {even.join(", ")}</p>
          <p><strong>Odd:</strong> {odd.join(", ")}</p>
        </div>
        <div className="sv-panel">
          <h3>1,089 Magic Trick</h3>
          <ol className="sv-list">
            {steps.map((st) => <li key={st}>{st}</li>)}
          </ol>
        </div>
      </div>
      {note && <div className="sv-callout">{note}</div>}
    </div>
  );
}

function AngleExplorer({ data, title }: { data: Record<string, unknown>; title: string }) {
  const [deg, setDeg] = useState(Number(data.defaultAngle ?? 90));
  const kind = deg < 90 ? "Acute Angle" : deg === 90 ? "Right Angle" : deg < 180 ? "Obtuse Angle" : "Straight Angle";
  const color = deg < 90 ? "#38bdf8" : deg === 90 ? "#34d399" : "#f59e0b";
  const rad = (deg * Math.PI) / 180;
  const cx = 190;
  const cy = 175;
  const r = 115;
  const x2 = cx + r * Math.cos(-rad);
  const y2 = cy + r * Math.sin(-rad);
  const arcR = 42;
  const ax2 = cx + arcR * Math.cos(-rad);
  const ay2 = cy + arcR * Math.sin(-rad);
  const large = deg > 180 ? 1 : 0;
  return (
    <div className="sv-card">
      <span className="sv-badge">Interactive Angle Explorer</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-angle-layout">
        <svg viewBox="0 0 380 220" className="sv-svg sv-angle-svg" role="img" aria-label={`${deg} degree ${kind}`}>
          <line x1={cx} y1={cy} x2={cx + r} y2={cy} stroke="#e2e8f0" strokeWidth="5" strokeLinecap="round" />
          <line x1={cx} y1={cy} x2={x2} y2={y2} stroke={color} strokeWidth="5" strokeLinecap="round" />
          {deg === 90 ? (
            <rect x={cx} y={cy - 28} width="28" height="28" fill="none" stroke={color} strokeWidth="3" />
          ) : (
            <path d={`M ${cx + arcR} ${cy} A ${arcR} ${arcR} 0 ${large} 0 ${ax2} ${ay2}`} fill="none" stroke={color} strokeWidth="3.5" />
          )}
          <circle cx={cx} cy={cy} r="6" fill="#f4bc66" />
          <text x={cx + 52} y={cy - 36} fill={color} fontSize="22" fontWeight="700">{deg}°</text>
        </svg>
        <div className="sv-angle-ctrl">
          <div className="sv-kind-pill" style={{ borderColor: color, color }}>{kind}</div>
          <label className="sv-slider-label">
            Move slider: <strong>{deg}°</strong>
            <input
              type="range"
              aria-label="Adjust angle degrees"
              min={15}
              max={165}
              step={5}
              value={deg}
              onChange={(e) => setDeg(Number(e.target.value))}
            />
          </label>
          <div className="sv-chips">
            <button type="button" className="sv-chip-btn" onClick={() => setDeg(45)}>45° Acute</button>
            <button type="button" className="sv-chip-btn" onClick={() => setDeg(90)}>90° Right</button>
            <button type="button" className="sv-chip-btn" onClick={() => setDeg(125)}>125° Obtuse</button>
          </div>
        </div>
      </div>
    </div>
  );
}

function Shapes2D({ data, title }: { data: Record<string, unknown>; title: string }) {
  const shapes = (data.shapes as { name: string; vertices: number; sides: number; angles: number; note: string }[]) || [];
  return (
    <div className="sv-card">
      <span className="sv-badge">2D Shapes Explorer</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-grid-3">
        {shapes.map((sh) => (
          <div key={sh.name} className="sv-shape-box">
            <svg viewBox="0 0 120 90" className="sv-mini-svg" aria-hidden="true">
              {sh.name === "Triangle" && <polygon points="60,12 18,76 102,76" fill="#38bdf822" stroke="#38bdf8" strokeWidth="3.5" />}
              {sh.name === "Rectangle" && <rect x="16" y="22" width="88" height="48" fill="#f59e0b22" stroke="#f59e0b" strokeWidth="3.5" />}
              {sh.name === "Square" && <rect x="30" y="14" width="60" height="60" fill="#34d39922" stroke="#34d399" strokeWidth="3.5" />}
            </svg>
            <h3>{sh.name}</h3>
            <p className="sv-stats">{sh.vertices} vertices · {sh.sides} sides · {sh.angles} angles</p>
            <small>{sh.note}</small>
          </div>
        ))}
      </div>
    </div>
  );
}

function Shapes3DTable({ data, title }: { data: Record<string, unknown>; title: string }) {
  const rows = (data.rows as { shape: string; v: number; f: number; e: number; base: string }[]) || [];
  return (
    <div className="sv-card">
      <span className="sv-badge">3D Geometry Properties</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-table-wrap">
        <table className="sv-table">
          <thead>
            <tr>
              <th>3D Shape</th>
              <th>Vertices (V)</th>
              <th>Faces (F)</th>
              <th>Edges (E)</th>
              <th>Base</th>
              <th>Check (V + F − E)</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.shape}>
                <td><strong>{r.shape}</strong></td>
                <td>{r.v}</td>
                <td>{r.f}</td>
                <td>{r.e}</td>
                <td>{r.base}</td>
                <td className="sv-ok">{r.v + r.f - r.e}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function PrismPyramid({ data, title }: { data: Record<string, unknown>; title: string }) {
  return (
    <div className="sv-card">
      <span className="sv-badge">Compare 3D Solids</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-grid-2">
        <div className="sv-panel">
          <h3>Prism (e.g. Triangular / Rectangular)</h3>
          <p>{String(data.prism ?? "")}</p>
        </div>
        <div className="sv-panel">
          <h3>Pyramid (e.g. Square Pyramid)</h3>
          <p>{String(data.pyramid ?? "")}</p>
        </div>
      </div>
    </div>
  );
}

function ConcentricCircles({ data, title }: { data: Record<string, unknown>; title: string }) {
  const radii = (data.radii as number[]) || [30, 52, 74];
  const [activeIdx, setActiveIdx] = useState(2);
  const colors = ["#38bdf8", "#34d399", "#f4bc66"];
  return (
    <div className="sv-card">
      <span className="sv-badge">Interactive Circles</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-angle-layout">
        <svg viewBox="0 0 220 200" className="sv-svg sv-circle-svg" role="img" aria-label="Concentric circles">
          {radii.map((r, idx) => (
            <circle
              key={r}
              cx="110"
              cy="100"
              r={r}
              fill={idx === activeIdx ? `${colors[idx]}20` : "none"}
              stroke={colors[idx]}
              strokeWidth={idx === activeIdx ? 4.5 : 2.5}
            />
          ))}
          <line x1="110" y1="100" x2={110 + radii[activeIdx]} y2="100" stroke="#f8fafc" strokeWidth="2.5" strokeDasharray="4 3" />
          <circle cx="110" cy="100" r="5" fill="#f4bc66" />
          <text x={110 + radii[activeIdx] / 2} y="92" fill="#f8fafc" fontSize="13" textAnchor="middle">r = {radii[activeIdx]}</text>
        </svg>
        <div className="sv-angle-ctrl">
          <p className="sv-note">{String(data.note ?? "")}</p>
          <div className="sv-chips">
            {radii.map((r, idx) => (
              <button
                type="button"
                key={r}
                className={"sv-chip-btn " + (activeIdx === idx ? "active" : "")}
                onClick={() => setActiveIdx(idx)}
              >
                Circle {idx + 1} (r={r})
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function EngThemeCard({ data, title }: { data: Record<string, unknown>; title: string }) {
  const points = (data.points as string[]) || [];
  const palette = String(data.palette ?? "sky");
  return (
    <div className={`sv-card sv-eng-${palette}`}>
      <span className="sv-badge">{String(data.badge ?? "English Explorer")}</span>
      <h2 className="sv-title">{String(data.heading ?? title)}</h2>
      <ul className="sv-bullets">
        {points.map((pt) => <li key={pt}>{pt}</li>)}
      </ul>
    </div>
  );
}

function EngVocabCards({ data, title }: { data: Record<string, unknown>; title: string }) {
  const words = (data.words as { word: string; pronounce: string; meaning: string; example: string }[]) || [];
  return (
    <div className="sv-card">
      <span className="sv-badge">Vocabulary &amp; Pronunciation</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-grid-3">
        {words.map((w) => (
          <div key={w.word} className="sv-vocab-card">
            <div className="sv-vocab-word">{w.word}</div>
            <div className="sv-vocab-pro">/{w.pronounce}/</div>
            <p className="sv-vocab-mean">{w.meaning}</p>
            <small className="sv-vocab-ex">&ldquo;{w.example}&rdquo;</small>
          </div>
        ))}
      </div>
    </div>
  );
}

function EngRhymePairs({ data, title }: { data: Record<string, unknown>; title: string }) {
  const pairs = (data.pairs as [string, string][]) || [];
  return (
    <div className="sv-card">
      <span className="sv-badge">Rhyming Words</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-rhyme-grid">
        {pairs.map(([a, b]) => (
          <div key={a + b} className="sv-rhyme-pill">
            <span>{a}</span>
            <em>↔</em>
            <span>{b}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function EngGrammarBank({ data, title }: { data: Record<string, unknown>; title: string }) {
  const cols = (data.columns as { title: string; words: string[] }[]) || [];
  return (
    <div className="sv-card">
      <span className="sv-badge">Language &amp; Grammar</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-grid-3">
        {cols.map((c) => (
          <div key={c.title} className="sv-panel">
            <h3>{c.title}</h3>
            <div className="sv-chips">
              {c.words.map((w) => <span key={w} className="sv-chip">{w}</span>)}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function EngComprehension({ data, title }: { data: Record<string, unknown>; title: string }) {
  const prompts = (data.prompts as { q: string; a: string }[]) || [];
  const [shown, setShown] = useState<Record<number, boolean>>({});
  return (
    <div className="sv-card">
      <span className="sv-badge">Comprehension &amp; Steps</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-qa-list">
        {prompts.map((p, idx) => (
          <div key={p.q} className="sv-qa-item">
            <div className="sv-qa-q">
              <strong>{p.q}</strong>
              <button
                type="button"
                className="sv-chip-btn"
                onClick={() => setShown((s) => ({ ...s, [idx]: !s[idx] }))}
              >
                {shown[idx] ? "Hide" : "Show answer"}
              </button>
            </div>
            {shown[idx] && <p className="sv-qa-a">{p.a}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}

function EngColourMix({ data, title }: { data: Record<string, unknown>; title: string }) {
  const left = (data.left as { label: string; color: string }) || { label: "Blue", color: "#3b82f6" };
  const right = (data.right as { label: string; color: string }) || { label: "Pink", color: "#ec4899" };
  const result = (data.result as { label: string; color: string }) || { label: "Purple", color: "#a855f7" };
  return (
    <div className="sv-card">
      <span className="sv-badge">Colour Mixing Science</span>
      <h2 className="sv-title">{title}</h2>
      <div className="sv-mix-row">
        <div className="sv-swatch" style={{ background: left.color }}><span>{left.label}</span></div>
        <span className="sv-op">+</span>
        <div className="sv-swatch" style={{ background: right.color }}><span>{right.label}</span></div>
        <span className="sv-op">=</span>
        <div className="sv-swatch result" style={{ background: result.color }}><span>{result.label}</span></div>
      </div>
      <p className="sv-note">{String(data.caption ?? "")}</p>
    </div>
  );
}
