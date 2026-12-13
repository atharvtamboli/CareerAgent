import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";

export function Panel({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      aria-labelledby="panel-title"
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <article>
        <div className="flex justify-between items-start gap-4">
          <h2 id="panel-title">{title}</h2>
          <button className="icon-button" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </article>
    </dialog>
  );
}
