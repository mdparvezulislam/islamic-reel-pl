import React, { useMemo, useRef, useState } from "react";

interface VirtualizedListProps<T> {
  items: T[];
  rowHeight: number;
  height?: number;
  overscan?: number;
  getKey: (item: T, index: number) => string;
  renderRow: (item: T, index: number) => React.ReactNode;
  emptyState?: React.ReactNode;
  ariaLabel?: string;
}

/**
 * Zero-dependency windowed virtual scroll list keeping DOM node count tiny on M1 8GB.
 */
export function VirtualizedList<T>({
  items,
  rowHeight,
  height = 480,
  overscan = 4,
  getKey,
  renderRow,
  emptyState,
  ariaLabel = "Virtualized list",
}: VirtualizedListProps<T>) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const [scrollTop, setScrollTop] = useState(0);

  const totalHeight = items.length * rowHeight;

  const { startIndex, endIndex, offsetY } = useMemo(() => {
    const start = Math.max(0, Math.floor(scrollTop / rowHeight) - overscan);
    const visibleCount = Math.ceil(height / rowHeight) + overscan * 2;
    const end = Math.min(items.length, start + visibleCount);
    return {
      startIndex: start,
      endIndex: end,
      offsetY: start * rowHeight,
    };
  }, [scrollTop, rowHeight, height, overscan, items.length]);

  const visibleItems = items.slice(startIndex, endIndex);

  if (items.length === 0) {
    return (
      <div className="p-8 text-center text-sm text-studio-muted border border-dashed border-studio-border rounded-control">
        {emptyState ?? "No matching records."}
      </div>
    );
  }

  return (
    <div
      ref={scrollRef}
      role="list"
      aria-label={ariaLabel}
      onScroll={(e) => setScrollTop(e.currentTarget.scrollTop)}
      className="studio-scroll relative overflow-y-auto overflow-x-hidden rounded-control border border-studio-border bg-studio-bg"
      style={{ maxHeight: `${height}px` }}
    >
      <div style={{ height: `${totalHeight}px`, position: "relative" }}>
        <div
          style={{
            transform: `translateY(${offsetY}px)`,
            position: "absolute",
            top: 0,
            left: 0,
            right: 0,
          }}
        >
          {visibleItems.map((item, idx) => {
            const actualIndex = startIndex + idx;
            return (
              <div
                key={getKey(item, actualIndex)}
                role="listitem"
                style={{ height: `${rowHeight}px` }}
                className="box-border"
              >
                {renderRow(item, actualIndex)}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
