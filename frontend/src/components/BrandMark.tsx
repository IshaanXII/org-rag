export function BrandMark({ small = false }: { small?: boolean }) {
  return (
    <div className={`brand-mark${small ? " small" : ""}`} aria-hidden="true">
      R
    </div>
  );
}
