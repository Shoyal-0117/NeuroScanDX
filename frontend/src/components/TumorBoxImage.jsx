const NEON = "#39ff14"; // same as NEON in backend/services/report.py

/** The plain scan with a neon box around each outlined region, and the predicted type as a tag. */
export default function TumorBoxImage({ src, width, height, boxes, name }) {
  // All sizes are in image pixels, so the drawing scales with the picture.
  const text = Math.max(width, height) * 0.042;
  const tagWidth = (name.length * 0.56 + 0.8) * text;
  const tagHeight = text * 1.5;
  const [largest] = boxes;
  // Above the largest box, or below it when there is no room above.
  const above = largest.y - tagHeight;
  const tagY = above >= 0 ? above : Math.min(largest.y + largest.height, height - tagHeight);
  const tagX = Math.max(0, Math.min(largest.x, width - tagWidth));
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="absolute inset-0 size-full"
      role="img"
      aria-label={`The scan with a box around the predicted ${name.toLowerCase()}`}
    >
      <image href={src} width={width} height={height} />
      <g style={{ filter: `drop-shadow(0 0 ${text * 0.25}px ${NEON})` }}>
        {boxes.map((box) => (
          <rect
            key={`${box.x} ${box.y}`}
            {...box}
            fill="none"
            stroke={NEON}
            strokeWidth="3"
            vectorEffect="non-scaling-stroke"
          />
        ))}
      </g>
      <rect x={tagX} y={tagY} width={tagWidth} height={tagHeight} fill={NEON} />
      <text
        x={tagX + tagWidth / 2}
        y={tagY + tagHeight * 0.71}
        textAnchor="middle"
        fontSize={text}
        fontWeight="700"
        fill="#06210a"
      >
        {name}
      </text>
    </svg>
  );
}
