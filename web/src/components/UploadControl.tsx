import { useState } from "react";
import { Btn } from "./Btn";
import { Icon } from "./Icon";
import { SegmentedControl } from "./SegmentedControl";

type Privacy = "Private" | "Public";
interface Props { jobId: string; blockedReason: string | null }

/** Upload to TikTok: only rendered when switched on in Settings. Experimental, off for
 *  any blocking issue, and never sends anything without an explicit confirmation that
 *  shows the privacy setting. */
export function UploadControl({ jobId, blockedReason }: Props) {
  const [confirming, setConfirming] = useState(false);
  const [privacy, setPrivacy] = useState<Privacy>("Private");
  const [state, setState] = useState<"idle" | "sending" | "done" | "failed">("idle");
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const send = async () => {
    setState("sending"); setError(null);
    try {
      const r = await fetch(`/api/jobs/${encodeURIComponent(jobId)}/upload`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ privacy: privacy.toLowerCase(), confirmed: true }),
      });
      const body = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(body.detail ?? "The upload didn’t go through.");
      setUrl(body.url ?? null); setState("done"); setConfirming(false);
    } catch (e) { setError((e as Error).message); setState("failed"); }
  };

  if (state === "done") {
    return <span className="st c-ready"><Icon name="check" /><span>Uploaded as {privacy}</span>{url && <a href={url} target="_blank" rel="noreferrer" style={{ color: "var(--ac)", marginLeft: 6 }}>View</a>}</span>;
  }
  return (
    <>
      <Btn dis={!!blockedReason || state === "sending"} title={blockedReason ?? "Upload to TikTok (Experimental)"} onClick={() => setConfirming(true)}>
        Upload to TikTok
      </Btn>
      <span className="tag">Experimental</span>
      {confirming && (
        <div className="pn" role="alertdialog" aria-label="Confirm TikTok upload"
          style={{ position: "absolute", right: 32, top: 72, zIndex: 10, width: 360, display: "flex", flexDirection: "column", gap: 12, boxShadow: "var(--shadow)" }}>
          <div style={{ fontWeight: 600 }}>Upload to TikTok?</div>
          <div className="s13 t2">Automated posting may break TikTok’s terms of service. You are responsible for what you publish.</div>
          <div className="fl"><span className="lbl">Privacy</span>
            <SegmentedControl<Privacy> label="Privacy" options={["Private", "Public"]} value={privacy} onChange={setPrivacy} /></div>
          <div className="s13" aria-live="polite">This video will be posted as <strong>{privacy}</strong>.</div>
          {error && <div className="hint err" role="alert"><Icon name="x" /><span>{error}</span></div>}
          <div style={{ display: "flex", gap: 12 }}>
            <Btn kind="pri" onClick={send} dis={state === "sending"}>{state === "sending" ? "Uploading…" : "Confirm Upload"}</Btn>
            <Btn onClick={() => setConfirming(false)} dis={state === "sending"}>Cancel</Btn>
          </div>
        </div>
      )}
    </>
  );
}
