import { X } from "lucide-react";
import { type ReactNode, useEffect, useId, useRef } from "react";

/** The browser's own dialog: it traps focus, closes with Escape and returns focus afterwards. */
export function Dialog(props: { title: string; onClose: () => void; children: ReactNode }) {
  const box = useRef<HTMLDialogElement>(null);
  const title = useId();
  useEffect(() => {
    const dialog = box.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={box}
      aria-labelledby={title}
      onCancel={(event) => {
        event.preventDefault();
        props.onClose();
      }}
      onClick={(event) => event.target === box.current && props.onClose()}
      className="m-auto max-h-[85vh] w-[min(34rem,calc(100vw-2rem))] overflow-y-auto rounded-card border border-line bg-card p-0 text-ink backdrop:bg-ink/40"
    >
      <div className="p-6">
        <div className="flex items-start justify-between gap-4">
          <h2 id={title} className="pt-1.5 text-2xl">
            {props.title}
          </h2>
          <button
            type="button"
            aria-label="Close"
            onClick={props.onClose}
            className="grid size-11 shrink-0 place-items-center rounded-full hover:bg-ivory"
          >
            <X size={20} aria-hidden />
          </button>
        </div>
        <div className="mt-3 space-y-4">{props.children}</div>
      </div>
    </dialog>
  );
}
