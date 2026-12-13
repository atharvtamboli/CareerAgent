import { useEffect, useRef } from "react";
import { paintValley } from "@/lib/valley";

export function World({ crossing = false }: { crossing?: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const observer = new ResizeObserver(() => paintValley(canvas, crossing));
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [crossing]);
  return <canvas className="world" aria-hidden="true" ref={ref} />;
}
