/** Accepts the address forms the share button gives: watch, youtu.be, shorts. */
export function looksLikeYouTube(raw: string): boolean {
  let u: URL;
  try { u = new URL(/^https?:\/\//i.test(raw) ? raw : `https://${raw}`); } catch { return false; }
  const host = u.hostname.replace(/^www\.|^m\./, "");
  if (host === "youtu.be") return u.pathname.length > 1;
  if (host === "youtube.com" || host === "music.youtube.com") {
    return (u.pathname === "/watch" && !!u.searchParams.get("v")) || /^\/(shorts|live|embed)\/[\w-]+/.test(u.pathname);
  }
  return false;
}
