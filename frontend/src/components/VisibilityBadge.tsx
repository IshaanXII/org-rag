import type { Visibility } from "../types";

const LABELS: Record<Visibility, string> = {
  public: "Public",
  internal: "Company",
  department: "Department"
};

const TITLES: Record<Visibility, string> = {
  public: "Visible to everyone with access to the assistant",
  internal: "Visible to signed-in company employees",
  department: "Visible only to members of the owning department and admins"
};

export function VisibilityBadge({ visibility }: { visibility: Visibility }) {
  return (
    <span className={`visibility ${visibility}`} title={TITLES[visibility]}>
      {LABELS[visibility]}
    </span>
  );
}
