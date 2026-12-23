import { useState } from "react";

const GOLD = "#f59e0b";
const GREY = "#d1d5db";

// Five stars (F10).
//   Show only:  <StarRating value={4.5} />
//   Choose:     <StarRating value={rating} onChange={setRating} size={28} />
export default function StarRating({ value, onChange, size = 18 }) {
  const [hover, setHover] = useState(0);
  const canChoose = typeof onChange === "function";
  const shown = hover || value || 0;

  const stars = [1, 2, 3, 4, 5].map((star) => {
    // A half star when the average is e.g. 4.5
    const fill = shown >= star ? 1 : shown >= star - 0.5 ? 0.5 : 0;
    const starStyle = {
      fontSize: size,
      lineHeight: 1,
      backgroundImage: `linear-gradient(90deg, ${GOLD} ${fill * 100}%, ${GREY} ${fill * 100}%)`,
      WebkitBackgroundClip: "text",
      backgroundClip: "text",
      color: "transparent",
    };

    if (!canChoose) {
      return (
        <span key={star} style={starStyle} aria-hidden="true">
          ★
        </span>
      );
    }
    return (
      <button
        key={star}
        type="button"
        style={{ border: "none", background: "none", padding: "0 2px", cursor: "pointer" }}
        onMouseEnter={() => setHover(star)}
        onMouseLeave={() => setHover(0)}
        onClick={() => onChange(star)}
        aria-label={star + (star === 1 ? " star" : " stars")}
        title={star + (star === 1 ? " star" : " stars")}
      >
        <span style={starStyle}>★</span>
      </button>
    );
  });

  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: canChoose ? 0 : 1 }} aria-label={`${value || 0} out of 5`}>
      {stars}
    </span>
  );
}