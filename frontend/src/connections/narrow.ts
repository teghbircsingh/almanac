import { useEffect, useState } from "react";

export function useNarrow() {
  const query = "(max-width: 767px)";
  const [narrow, setNarrow] = useState(() => !!window.matchMedia?.(query).matches);
  useEffect(() => {
    const media = window.matchMedia?.(query);
    const update = () => setNarrow(media.matches);
    media?.addEventListener("change", update);
    return () => media?.removeEventListener("change", update);
  }, []);
  return narrow;
}
