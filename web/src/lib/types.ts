export type JobStatus = "run" | "ready" | "warn" | "block" | "fail" | "queued";

export interface TickMark { t: number; kind: "w" | "b"; label?: string }

export interface Job {
  id: string;
  title: string;              // transliterated surah name, e.g. "Al-Mulk"
  ref: string;                // "67:1–5"
  status: JobStatus;
  text: string;               // "Ready · 2 warnings", "Rendering 64%", "Failed · Disk full"
  durs?: number[] | null;     // per-ayah-segment seconds for the mini strip
  reps?: number[];            // 1-based segment numbers that are repeats
  ticks?: TickMark[];
  prog?: number | null;       // 0..1 while running
  startedAt?: string;
  size?: string | null;
  duration?: string | null;
}

export interface SurahInfo {
  number: number;
  name: string;               // transliterated, from the Quran source ("Al-Mulk")
  name_ar: string;            // Arabic, from the Quran source
  ayahs: number;
}

export type StyleOpt = "Mushaf" | "Word-pop";
export type AspectOpt = "Portrait" | "Landscape";
export type BackgroundOpt = "Nature footage" | "Source video, blurred";
export type MoodOpt = string;        // "Auto" or any mood the server lists (config sourcing.moods)
export type TextThemeOpt = string;   // "Classic", "Night Blue", ... from /api/looks

export interface Look {
  style: StyleOpt;
  aspect: AspectOpt;
  background: BackgroundOpt;
  mood: MoodOpt;
  text_theme: TextThemeOpt;
}

export interface Settings {
  output_dir: string;
  look: Look;
  tiktok_enabled: boolean;
  keys: { footage_pixabay: string; footage_pexels: string };   // masked on read
}

export interface DepCheck {
  id: string;
  label: string;
  ok: boolean;
  detail: string;
  fix?: string;                // copyable command when missing
}

export interface SetupStatus {
  deps: DepCheck[];
  models: { id: string; label: string; size_bytes: number; done_bytes: number; ready: boolean }[];
  free_bytes: number;
  accepted_notice: boolean;
}

export interface TextThemeInfo { id: string; label: string; color: string; accent: string }
export interface LookChoices { moods: string[]; text_themes: TextThemeInfo[]; bright_moods: string[] }
