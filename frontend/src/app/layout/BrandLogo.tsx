/**
 * Shared brand mark.
 *
 * Uses the real DataMentor artwork from /public rather than a generic icon, so
 * the product identity is consistent across the sidebar, auth screens and the
 * browser tab. The PNG has a transparent background, so no wrapper colour is
 * needed and it sits correctly on the dark surfaces.
 */
export function BrandLogo({ className = '' }: { className?: string }) {
  return (
    <img
      src="/logo.png"
      alt="DataMentor AI"
      className={`select-none object-contain ${className}`}
      draggable={false}
    />
  );
}
