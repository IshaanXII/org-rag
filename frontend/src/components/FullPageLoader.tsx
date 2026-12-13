import { BrandMark } from "./BrandMark";

export function FullPageLoader() {
  return (
    <div className="full-loader">
      <BrandMark />
      <span className="spinner dark" />
      <p>Loading workspace…</p>
    </div>
  );
}
