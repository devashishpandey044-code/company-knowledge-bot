import { useId } from "react";

import { cn } from "@/lib/utils";

// The Cairn monogram: a bold "C" cut into three stacked stones.
const ARC = "M47.3 19.1A20 20 0 1 0 47.3 44.9";
const BANDS = [
  { y: 0, height: 24.5 }, // top stone
  { y: 27.5, height: 9 }, // middle stone
  { y: 39.5, height: 30 }, // base stone
];

// Colors come from CSS variables (index.css), so the mark follows light and dark themes
const THEMED = ["var(--logo-top)", "var(--logo-mid)", "var(--logo-base)"];
const ON_DARK = ["#3b82f6", "#60a5fa", "#bfdbfe"];

export function LogoMark({ className, onDark = false }: { className?: string; onDark?: boolean }) {
  // Every mark on the page needs its own clip-path ids
  const id = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const colors = onDark ? ON_DARK : THEMED;
  return (
    <svg viewBox="0 0 64 64" className={cn("size-7", className)} aria-hidden>
      <defs>
        {BANDS.map((band, index) => (
          <clipPath key={index} id={`${id}-${index}`}>
            <rect x="0" y={band.y} width="64" height={band.height} />
          </clipPath>
        ))}
      </defs>
      {BANDS.map((_, index) => (
        <path
          key={index}
          d={ARC}
          fill="none"
          stroke={colors[index]}
          strokeWidth="12"
          clipPath={`url(#${id}-${index})`}
        />
      ))}
    </svg>
  );
}

export function Logo({ inverted = false }: { inverted?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2">
      <LogoMark onDark={inverted} />
      <span
        className={cn(
          "text-[19px] leading-none font-semibold tracking-[-0.01em]",
          inverted ? "text-white" : "text-[var(--logo-text)]",
        )}
      >
        Cairn
      </span>
    </span>
  );
}
