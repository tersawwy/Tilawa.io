/** An Arabic string from the app's Quran source (or a labelled placeholder bar
 *  while the source is unavailable). Never typed by hand. */
export function ArabicName({ text }: { text?: string | null }) {
  if (!text) {
    return (
      <bdi
        lang="ar"
        dir="rtl"
        className="ar-ph"
        title="Arabic name from data"
        role="img"
        aria-label="Arabic surah name, shown from data"
      />
    );
  }
  return <bdi lang="ar" dir="rtl" className="ar" style={{ fontSize: 18 }}>{text}</bdi>;
}
