import React, { useEffect, useMemo, useRef, useState } from 'react';

const FALLBACK_MSG = '尚未載入資料';

function summarizeFrames(frames = []) {
  const totalFrames = frames.length;
  let contacts = 0;
  let bounces = 0;
  for (const f of frames) {
    const events = Array.isArray(f?.events) ? f.events : [];
    contacts += events.filter((e) => e?.type === 'racket_contact').length;
    bounces += events.filter((e) => e?.type === 'bounce').length;
  }
  return { totalFrames, contacts, bounces };
}

function summarizeSpeed(frames = []) {
  const speeds = frames
    .map((f) => f?.ball?.speed)
    .filter((v) => typeof v === 'number');
  if (!speeds.length) return null;
  const avg = speeds.reduce((a, b) => a + b, 0) / speeds.length;
  const max = Math.max(...speeds);
  return { avg: Number(avg.toFixed(2)), max: Number(max.toFixed(2)) };
}

function formatTime(sec) {
  if (!sec && sec !== 0) return 'N/A';
  const m = Math.floor(sec / 60)
    .toString()
    .padStart(2, '0');
  const s = Math.floor(sec % 60)
    .toString()
    .padStart(2, '0');
  return `${m}:${s}`;
}

function estimateFrame(timeSec, fps) {
  if (!fps || !timeSec && timeSec !== 0) return 'N/A';
  return Math.round(timeSec * fps);
}

export default function App() {
  const [paths, setPaths] = useState(null);
  const [world, setWorld] = useState(null);
  const [video, setVideo] = useState(null);
  const [pythonPath, setPythonPath] = useState('');
  const [inputPath, setInputPath] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [fileUrls, setFileUrls] = useState({ output: '', minicourt: '' });
  const [currentTime, setCurrentTime] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const mainVideoRef = useRef(null);
  const minicourtVideoRef = useRef(null);
  const retryRef = useRef(0);

  const worldSummary = useMemo(() => summarizeFrames(world?.frames), [world]);
  const speedSummary = useMemo(() => summarizeSpeed(world?.frames), [world]);
  
  const fps = world?.metadata?.fps || 30;
  const totalFrames = worldSummary?.totalFrames || 0;
  const currentFrame = Math.round(currentTime * fps);

  function ensureApi() {
    if (window.api) {
      setError((prev) => (prev?.includes('Electron 橋接未載入') ? '' : prev));
      return window.api;
    }
    setError('Electron 橋接未載入，請以 npm run dev 啟動 Electron（不要直接在瀏覽器開 5173）。');
    return null;
  }

  useEffect(() => {
    bootstrapDefaults();
    const timer = setInterval(() => {
      if (window.api) {
        clearInterval(timer);
      } else if (retryRef.current < 5) {
        retryRef.current += 1;
        bootstrapDefaults();
      } else {
        clearInterval(timer);
      }
    }, 800);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (isPlaying) {
      mainVideoRef.current?.play().catch(console.error);
      minicourtVideoRef.current?.play().catch(console.error);
    } else {
      mainVideoRef.current?.pause();
      minicourtVideoRef.current?.pause();
    }
  }, [isPlaying]);

  function handlePlayPause() {
    setIsPlaying(!isPlaying);
  }

  function handleSeek(e) {
    const frame = Number(e.target.value);
    const time = frame / fps;
    setCurrentTime(time);
    if (mainVideoRef.current) mainVideoRef.current.currentTime = time;
    if (minicourtVideoRef.current) minicourtVideoRef.current.currentTime = time;
  }

  function handleMainTimeUpdate(t) {
    setCurrentTime(t);
    if (minicourtVideoRef.current) {
      const diff = Math.abs(minicourtVideoRef.current.currentTime - t);
      if (diff > 0.15) {
        minicourtVideoRef.current.currentTime = t;
      }
    }
  }

  async function bootstrapDefaults() {
    const api = ensureApi();
    if (!api) return;
    try {
      setLoading(true);
      const [defaults, defaultPython] = await Promise.all([
        api.getDefaultPaths(),
        api.getDefaultPython(),
      ]);
      setPaths(defaults || null);
      if (defaultPython) setPythonPath(defaultPython);
    } catch (err) {
      setError(err?.message || '載入失敗');
    } finally {
      setLoading(false);
    }
  }

  async function handlePickInputVideo() {
    const api = ensureApi();
    if (!api) return;
    try {
      const file = await api.pickVideo();
      if (!file) return;
      setInputPath(file);
    } catch (err) {
      setError(err?.message || '讀取失敗');
    }
  }

  async function handlePickWorld() {
    const api = ensureApi();
    if (!api) return;
    try {
      const file = await api.pickJson();
      if (!file) return;
      setLoading(true);
      const data = await api.readJson(file);
      setWorld(data);
      setPaths((p) => ({ ...p, world: file }));
    } catch (err) {
      setError(err?.message || '讀取失敗');
    } finally {
      setLoading(false);
    }
  }

  async function handlePickVideoJson() {
    const api = ensureApi();
    if (!api) return;
    try {
      const file = await api.pickJson();
      if (!file) return;
      setLoading(true);
      const data = await api.readJson(file);
      setVideo(data);
      setPaths((p) => ({ ...p, video: file }));
    } catch (err) {
      setError(err?.message || '讀取失敗');
    } finally {
      setLoading(false);
    }
  }

  async function handlePickOutputVideo() {
    const api = ensureApi();
    if (!api) return;
    try {
      const file = await api.pickVideo();
      if (!file) return;
      const url = await api.toFileUrl(file);
      setFileUrls((u) => ({ ...u, output: url }));
      setPaths((p) => ({ ...p, outputVideo: file }));
    } catch (err) {
      setError(err?.message || '影片載入失敗');
    }
  }

  async function handlePickMinicourt() {
    const api = ensureApi();
    if (!api) return;
    try {
      const file = await api.pickVideo();
      if (!file) return;
      const url = await api.toFileUrl(file);
      setFileUrls((u) => ({ ...u, minicourt: url }));
      setPaths((p) => ({ ...p, minicourtVideo: file }));
    } catch (err) {
      setError(err?.message || '影片載入失敗');
    }
  }

  async function handleSetPythonPath() {
    const api = ensureApi();
    if (!api) return;
    try {
      const picked = await api.pickExecutable();
      if (picked) setPythonPath(picked);
    } catch (err) {
      setError(err?.message || '選擇 Python 失敗');
    }
  }

  async function handleRunPipeline() {
    const api = ensureApi();
    if (!api) return;
    if (!inputPath) {
      setError('請先選擇輸入影片');
      return;
    }
    try {
      setError('');
      setLoading(true);
      const { outputs } = await api.runPipeline({ inputPath, pythonPath });

      const [worldJson, videoJson, outUrl, miniUrl] = await Promise.all([
        api.readJson(outputs.world_json),
        api.readJson(outputs.video_json),
        api.toFileUrl(outputs.output_video),
        api.toFileUrl(outputs.minicourt_video),
      ]);

      setWorld(worldJson);
      setVideo(videoJson);
      setPaths({
        world: outputs.world_json,
        video: outputs.video_json,
        outputVideo: outputs.output_video,
        minicourtVideo: outputs.minicourt_video,
      });
      setFileUrls({ output: outUrl, minicourt: miniUrl });
    } catch (err) {
      setError(err?.message || 'Pipeline 執行失敗');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app-container">
      {loading && (
        <div className="loading-overlay">
          <div>處理中，請稍候...</div>
        </div>
      )}

      <div className="header">
        <h1>Tennis Analysis Desktop</h1>
        <p>React + Electron 深度學習網球分析平台</p>
      </div>

      <div className="video-grid">
        <VideoCard
          title="主視角分析"
          src={fileUrls.output}
          refObj={mainVideoRef}
          onTimeUpdate={(t) => handleMainTimeUpdate(t)}
          meta={world?.metadata}
          noControls
        />
        <VideoCard
          title="Mini-Court 俯視圖"
          src={fileUrls.minicourt}
          refObj={minicourtVideoRef}
          noControls
        />
      </div>

      <div className="card">
        <div className="control-bar">
          <button className="btn btn-icon" onClick={handlePlayPause}>
            {isPlaying ? '⏸' : '▶'}
          </button>
          <input
            type="range"
            min="0"
            max={totalFrames}
            value={currentFrame}
            onChange={handleSeek}
          />
          <div className="text-mono" style={{ minWidth: '140px', textAlign: 'right', color: 'white' }}>
            {formatTime(currentTime)} / Frame: {currentFrame}
          </div>
        </div>
      </div>

      <div className="grid-row">
        <StatCard
          title="總幀數"
          value={worldSummary?.totalFrames ?? FALLBACK_MSG}
          hint="Total Frames"
        />
        <StatCard
          title="擊球次數"
          value={worldSummary ? worldSummary.contacts : FALLBACK_MSG}
          hint="Racket Contacts"
        />
        <StatCard
          title="落地次數"
          value={worldSummary ? worldSummary.bounces : FALLBACK_MSG}
          hint="Ball Bounces"
        />
        <StatCard
          title="平均球速"
          value={speedSummary ? `${speedSummary.avg} m/s` : FALLBACK_MSG}
          hint="Average Speed"
        />
        <StatCard
          title="最高球速"
          value={speedSummary ? `${speedSummary.max} m/s` : FALLBACK_MSG}
          hint="Max Speed"
        />
      </div>

      {error && <div className="alert">{error}</div>}

      <div className="grid-row">
        <InfoCard
          title="Python 環境"
          value={pythonPath || '尚未設定'}
          actionLabel="設定"
          onAction={handleSetPythonPath}
        />
        <InfoCard
          title="輸入影片"
          value={inputPath || '尚未選擇'}
          actionLabel="選擇"
          onAction={handlePickInputVideo}
        />
        <ActionCard
          title="執行分析"
          onAction={handleRunPipeline}
          disabled={loading}
          description="啟動 AI 分析流程"
        />
      </div>

      <div className="grid-row">
        <InfoCard
          title="世界座標數據"
          value={paths?.world || FALLBACK_MSG}
          actionLabel="載入"
          onAction={handlePickWorld}
        />
        <InfoCard
          title="影像座標數據"
          value={paths?.video || FALLBACK_MSG}
          actionLabel="載入"
          onAction={handlePickVideoJson}
        />
      </div>
    </div>
  );
}

const VideoCard = React.forwardRef(function VideoCard({ title, src, meta, onTimeUpdate, refObj, actionLabel, onAction, noControls }, _ref) {
  return (
    <div className="card" style={{ padding: 0, overflow: 'hidden', border: 'none', background: 'transparent' }}>
      <div className="video-wrapper">
        <div className="video-overlay">{title}</div>
        {src ? (
          <video
            ref={refObj}
            key={src}
            src={src}
            controls={!noControls}
            onTimeUpdate={(e) => onTimeUpdate && onTimeUpdate(e.currentTarget.currentTime)}
          />
        ) : (
          <div style={{ padding: '40px', textAlign: 'center', color: '#64748b' }}>
            尚未載入影片
          </div>
        )}
      </div>
      {meta && (
        <div style={{ padding: '12px', fontSize: '0.85rem', color: '#94a3b8', display: 'flex', gap: '16px' }}>
          <span>FPS: {meta.fps ?? '-'}</span>
          <span>Duration: {meta.duration ?? '-'}s</span>
        </div>
      )}
    </div>
  );
});

function StatCard({ title, value, hint }) {
  return (
    <div className="card">
      <div className="card-header">
        <div className="card-title">{title}</div>
      </div>
      <div className="card-value">{value}</div>
      {hint && <div className="card-hint">{hint}</div>}
    </div>
  );
}

function InfoCard({ title, value, actionLabel, onAction }) {
  return (
    <div className="card">
      <div className="card-header">
        <div className="card-title">{title}</div>
        {actionLabel && onAction && (
          <button className="btn" style={{ fontSize: '0.8rem', padding: '4px 12px' }} onClick={onAction}>
            {actionLabel}
          </button>
        )}
      </div>
      <div className="text-mono" style={{ fontSize: '0.8rem', opacity: 0.8 }}>
        {value && value.length > 50 ? '...' + value.slice(-50) : value}
      </div>
    </div>
  );
}

function ActionCard({ title, description, onAction, disabled }) {
  return (
    <div className="card" style={{ borderColor: 'var(--primary)', background: 'rgba(59, 130, 246, 0.1)' }}>
      <div className="card-header">
        <div className="card-title" style={{ color: 'var(--primary)' }}>{title}</div>
        <button className="btn" onClick={onAction} disabled={disabled}>
          {disabled ? '處理中...' : '開始分析'}
        </button>
      </div>
      {description && <div className="card-hint" style={{ color: 'var(--text-main)' }}>{description}</div>}
    </div>
  );
}