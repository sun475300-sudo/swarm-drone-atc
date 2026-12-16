import React, { useEffect, useState } from "react";
import { getSnapshot, snapshotLabel } from "../api.js";

const REFRESH_MS = 2000;

export default function SnapshotPanel() {
  const [snap, setSnap] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    let timer;
    async function poll() {
      try {
        const data = await getSnapshot();
        if (active) {
          setSnap(data);
          setError(null);
        }
      } catch (e) {
        if (active) setError(e.message);
      } finally {
        if (active) timer = setTimeout(poll, REFRESH_MS);
      }
    }
    poll();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, []);

  const drones = snap?.drones || [];
  const conflicts = snap?.conflicts || [];

  return (
    <section className="card">
      <h2>공역 스냅샷</h2>
      <p className="hint" role="status">{error ? "조회 중단 · 최신 상태 확인 불가" : snapshotLabel(snap)}</p>
      {error && <p className="error">{error}</p>}
      {snap && snap.source !== "waiting" && !error && <div className="metrics">
        <div>
          <span className="num">{drones.length}</span>
          <span className="lbl">드론</span>
        </div>
        <div>
          <span className="num warn">{conflicts.length}</span>
          <span className="lbl">충돌 경고</span>
        </div>
      </div>}
    </section>
  );
}
