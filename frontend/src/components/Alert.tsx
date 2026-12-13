import { CircleAlert, CircleCheck, X } from "lucide-react";
import type { ReactNode } from "react";

export function Alert({
  variant,
  children,
  onClose
}: {
  variant: "error" | "success" | "warning";
  children: ReactNode;
  onClose?: () => void;
}) {
  return (
    <div className={`alert ${variant}`} role={variant === "error" ? "alert" : "status"}>
      <span className="alert-icon">
        {variant === "success" ? <CircleCheck size={17} /> : <CircleAlert size={17} />}
      </span>
      <div className="alert-body">{children}</div>
      {onClose && (
        <button type="button" className="alert-close" onClick={onClose} aria-label="Dismiss">
          <X size={15} />
        </button>
      )}
    </div>
  );
}
