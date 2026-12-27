import type { LinkSet } from "../api";
import { Dialog } from "../components/Dialog";
import { AboutLink } from "./Panel";
import { sentence } from "./words";

/** One connection with its evidence, for pages without the map's side panel. */
export function LinkDialog({ set, id, onClose }: { set: LinkSet; id: string; onClose: () => void }) {
  const link = set.links.find((l) => l.key === id);
  if (!link) return null;
  return (
    <Dialog title={sentence(link, set)} onClose={onClose}>
      <AboutLink link={link} map={set} />
    </Dialog>
  );
}
