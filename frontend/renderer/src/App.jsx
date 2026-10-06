import React, { useEffect, useRef, useState } from 'react';
import './index.css';

// Components
import ActivityBar from './components/ActivityBar';
import FileTree from './components/FileTree';
import VideoPlayer from './components/VideoPlayer';
import AnalysisPanel from './components/AnalysisPanel';
import VLMAssistant from './components/VLMAssistant';
import SettingsPanel from './components/SettingsPanel';

const DEFAULT_PANEL_HEIGHT = 200;
const MIN_PANEL_HEIGHT = 140;
const MIN_VIDEO_HEIGHT = 160;
const SPLITTER_HEIGHT = 24;

function clampPanelHeight(height) {
  const maxHeight = Math.max(MIN_PANEL_HEIGHT, window.innerHeight - MIN_VIDEO_HEIGHT - SPLITTER_HEIGHT);
  return Math.min(Math.max(height, MIN_PANEL_HEIGHT), maxHeight);
}

export default function App() {
  // API reference
  const [apiReady, setApiReady] = useState(false);

  // Panel states
  const [activePanel, setActivePanel] = useState('explorer'); // 'explorer' | 'settings'
  const [analysisTab, setAnalysisTab] = useState('overview');

  // Settings
  const [pythonPath, setPythonPath] = useState('');
  const [rootFolder, setRootFolder] = useState('');

  // Data states
  const [worldData, setWorldData] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [mainVideoUrl, setMainVideoUrl] = useState('');
  const [minicourtUrl, setMinicourtUrl] = useState('');
  const [worldJsonPath, setWorldJsonPath] = useState('');

  // Video playback
  const [currentTime, setCurrentTime] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const videoRef = useRef(null);
  const dragStartRef = useRef(null);
  const [panelHeight, setPanelHeight] = useState(() => {
    try {
      const saved = Number(window.localStorage.getItem('courtsight-panel-height'));
      return clampPanelHeight(Number.isFinite(saved) && saved > 0 ? saved : DEFAULT_PANEL_HEIGHT);
    } catch {
      return clampPanelHeight(DEFAULT_PANEL_HEIGHT);
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem('courtsight-panel-height', String(panelHeight));
    } catch {
      // The layout still works when storage is unavailable.
    }
  }, [panelHeight]);

  useEffect(() => {
    const handleResize = () => setPanelHeight((height) => clampPanelHeight(height));
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const handleSplitterPointerDown = (event) => {
    if (event.button !== 0) return;
    dragStartRef.current = { pointerId: event.pointerId, y: event.clientY, height: panelHeight };
    event.currentTarget.setPointerCapture(event.pointerId);
    event.preventDefault();
  };

  const handleSplitterPointerMove = (event) => {
    const drag = dragStartRef.current;
    if (!drag || drag.pointerId !== event.pointerId) return;
    setPanelHeight(clampPanelHeight(drag.height + drag.y - event.clientY));
  };

  const handleSplitterPointerUp = (event) => {
    if (dragStartRef.current?.pointerId !== event.pointerId) return;
    dragStartRef.current = null;
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
  };

  const handleSplitterKeyDown = (event) => {
    if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
      event.preventDefault();
      setPanelHeight((height) => clampPanelHeight(height + (event.key === 'ArrowUp' ? 24 : -24)));
    }
  };

  const toggleAnalysisSize = () => {
    setPanelHeight((height) => clampPanelHeight(height > 300 ? DEFAULT_PANEL_HEIGHT : window.innerHeight * 0.7));
  };

  // Ollama status
  const [ollamaStatus, setOllamaStatus] = useState({ running: false, models: [] });

  // Loading state
  const [loading, setLoading] = useState(false);
  const [processing, setProcessing] = useState(false); // Pipeline processing
  const [processingStatus, setProcessingStatus] = useState(''); // Processing status message
  const [error, setError] = useState('');

  // Get API reference
  const api = apiReady ? window.api : null;

  // Calculate total frames from worldData
  const fps = worldData?.metadata?.fps || 30;
  const totalFrames = worldData?.frames?.length || 0;

  // Initialize
  useEffect(() => {
    const init = async () => {
      // Wait for preload
      let retries = 0;
      while (!window.api && retries < 10) {
        await new Promise((r) => setTimeout(r, 200));
        retries++;
      }

      if (!window.api) {
        setError('Electron 橋接未載入，請以 npm run dev 啟動');
        return;
      }

      setApiReady(true);

      try {
        // Load defaults
        const [defaultPython, defaultPaths] = await Promise.all([
          window.api.getDefaultPython(),
          window.api.getDefaultPaths(),
        ]);

        if (defaultPython) setPythonPath(defaultPython);

        // Don't set default folder - let user choose via Settings or Explorer
        // This avoids path issues across different environments

        // Check Ollama status
        checkOllamaStatus();
      } catch (err) {
        console.error('Init error:', err);
      }
    };

    init();
  }, []);

  // Check Ollama status
  const checkOllamaStatus = async () => {
    if (!window.api) return;
    try {
      const status = await window.api.vlmCheckStatus();
      setOllamaStatus(status);
    } catch {
      setOllamaStatus({ running: false, models: [] });
    }
  };

  // Handle file selection from FileTree
  const handleSelectFile = async (file) => {
    if (!api) return;
    setSelectedFile(file);

    if (file.isVideo) {
      try {
        setLoading(true);
        setError('');
        setWorldData(null);
        setWorldJsonPath('');
        setMinicourtUrl('');
        const url = await api.toFileUrl(file.path);
        setMainVideoUrl(url);
        setIsPlaying(false);
        setCurrentTime(0);

        // Determine JSON path based on video filename
        const defaultPaths = await api.getDefaultPaths();
        const dataFolder = defaultPaths?.world?.replace(/[^/\\]+$/, '') || '';
        const videoName = file.name.replace(/\.[^.]+$/, ''); // e.g. "input_video1"

        // Try multiple possible JSON paths (order matters!)
        const possibleJsonPaths = [
          // New pipeline format: world_info_input_video1.json, world_info_input_video2.json, etc.
          `${dataFolder}world_info_${videoName}.json`,
          // video1 -> world_coordinate_info.json (legacy)
          videoName.includes('video1') ? defaultPaths?.world : null,
          // video2 -> video_info_video2.json (legacy)
          videoName.includes('video2') ? `${dataFolder}video_info_video2.json` : null,
          // Generic: video_info_XX.json format
          `${dataFolder}video_info_${videoName.replace('input_', '')}.json`,
          // Same name with .json extension
          file.path.replace(/\.[^.]+$/, '.json'),
        ].filter(Boolean);

        let loaded = false;
        for (const jsonPath of possibleJsonPaths) {
          try {
            const data = await api.readJson(jsonPath);
            if (data && data.frames) {
              setWorldData(data);
              setWorldJsonPath(jsonPath);
              console.log(`Loaded analysis: ${jsonPath}, ${data?.frames?.length} frames`);
              loaded = true;
              break;
            }
          } catch {
            // Try next path
          }
        }

        if (!loaded) {
          // No existing JSON found - auto-run pipeline
          console.log('No JSON found for:', videoName, '- starting pipeline...');
          setProcessing(true);
          setProcessingStatus('正在分析影片，請稍候...');

          try {
            const result = await api.runPipeline({
              inputPath: file.path,
              pythonPath: pythonPath || undefined,
            });

            console.log('Pipeline completed:', result);
            setProcessingStatus('分析完成，載入資料...');

            // Wait a moment for file system to sync
            await new Promise(r => setTimeout(r, 500));

            // Try to load the generated JSON
            const newJsonPath = `${dataFolder}world_info_${videoName}.json`;
            try {
              const data = await api.readJson(newJsonPath);
              if (data && data.frames) {
                setWorldData(data);
                setWorldJsonPath(newJsonPath);
                console.log('Loaded new analysis:', newJsonPath, data.frames.length, 'frames');
              }
            } catch (jsonErr) {
              console.error('Failed to load generated JSON:', jsonErr);
              setError('Pipeline 完成但無法載入分析資料');
            }
          } catch (pipelineErr) {
            console.error('Pipeline failed:', pipelineErr);
            setError(`Pipeline 執行失敗: ${pipelineErr.message}`);
          } finally {
            setProcessing(false);
            setProcessingStatus('');
          }
        }
      } catch (err) {
        setError(`無法載入影片: ${err.message}`);
      } finally {
        setLoading(false);
      }
    }

    if (file.isJson) {
      try {
        setLoading(true);
        const data = await api.readJson(file.path);
        setWorldData(data);
        setWorldJsonPath(file.path);

        // Check if there's video info in the JSON
        if (data?.metadata?.video_path) {
          try {
            const url = await api.toFileUrl(data.metadata.video_path);
            setMainVideoUrl(url);
          } catch {
            // Video path not valid
          }
        }
      } catch (err) {
        setError(`無法載入 JSON: ${err.message}`);
      } finally {
        setLoading(false);
      }
    }
  };

  // Handle folder picker
  const handlePickFolder = async () => {
    if (!api) return;
    try {
      const folder = await api.pickDirectory();
      if (folder) {
        setRootFolder(folder);
      }
    } catch (err) {
      setError(`選擇資料夾失敗: ${err.message}`);
    }
  };

  // Video controls
  const handlePlayPause = () => {
    setIsPlaying(!isPlaying);
  };

  const handleTimeUpdate = (time) => {
    setCurrentTime(time);
  };

  const handleSeek = (time) => {
    setCurrentTime(time);
  };

  const seekVideoTo = (time) => {
    const video = videoRef.current?.mainVideo;
    if (video && Number.isFinite(time)) {
      video.currentTime = time;
    }
  };

  return (
    <div className="vscode-layout" style={{ '--panel-height': `${panelHeight}px` }}>
      {/* Loading overlay */}
      {loading && (
        <div className="loading-overlay">
          處理中，請稍候...
        </div>
      )}

      {/* Processing overlay for pipeline */}
      {processing && (
        <div className="loading-overlay" style={{
          background: 'rgba(0, 0, 0, 0.85)',
          flexDirection: 'column',
          gap: '16px'
        }}>
          <div className="spinner" style={{
            width: '40px',
            height: '40px',
            border: '3px solid rgba(255,255,255,0.3)',
            borderTop: '3px solid #4FC3F7',
            borderRadius: '50%',
            animation: 'spin 1s linear infinite'
          }}></div>
          <div style={{ fontSize: '16px', color: '#fff' }}>{processingStatus}</div>
          <div style={{ fontSize: '12px', color: '#888' }}>
            首次分析影片需要較長時間，請耐心等候
          </div>
        </div>
      )}

      {/* Activity Bar */}
      <ActivityBar
        activePanel={activePanel}
        onPanelChange={setActivePanel}
      />

      {/* Left Sidebar */}
      {activePanel === 'explorer' && (
        <FileTree
          api={api}
          rootPath={rootFolder}
          selectedPath={selectedFile?.path}
          onSelectFile={handleSelectFile}
          onPickFolder={handlePickFolder}
        />
      )}

      {activePanel === 'settings' && (
        <SettingsPanel
          api={api}
          pythonPath={pythonPath}
          onSetPythonPath={setPythonPath}
          rootFolder={rootFolder}
          onSetRootFolder={setRootFolder}
          ollamaStatus={ollamaStatus}
          onRefreshOllama={checkOllamaStatus}
        />
      )}

      {/* Main Editor Area - Video Player */}
      <VideoPlayer
        ref={videoRef}
        mainVideoUrl={mainVideoUrl}
        minicourtVideoUrl={minicourtUrl}
        showMinicourt={!!minicourtUrl}
        onTimeUpdate={handleTimeUpdate}
        currentFile={selectedFile}
      />

      <div
        className="layout-splitter"
        role="separator"
        tabIndex={0}
        aria-label="調整影片與分析區高度"
        aria-orientation="horizontal"
        aria-controls="analysis-panel"
        aria-valuemin={MIN_PANEL_HEIGHT}
        aria-valuemax={Math.max(MIN_PANEL_HEIGHT, window.innerHeight - MIN_VIDEO_HEIGHT - SPLITTER_HEIGHT)}
        aria-valuenow={panelHeight}
        onPointerDown={handleSplitterPointerDown}
        onPointerMove={handleSplitterPointerMove}
        onPointerUp={handleSplitterPointerUp}
        onPointerCancel={handleSplitterPointerUp}
        onKeyDown={handleSplitterKeyDown}
        title="拖曳調整高度；方向鍵也可調整"
      >
        <span className="layout-splitter-grip" aria-hidden="true" />
        <button
          type="button"
          className="layout-splitter-action"
          onPointerDown={(event) => event.stopPropagation()}
          onClick={toggleAnalysisSize}
        >
          {panelHeight > 300 ? '還原版面' : '放大分析區'}
        </button>
      </div>

      {/* Bottom Panel - Analysis */}
      <AnalysisPanel
        activeTab={analysisTab}
        onTabChange={setAnalysisTab}
        worldData={worldData}
        onSeek={seekVideoTo}
      />

      {/* Right Panel - VLM Assistant */}
      <VLMAssistant
        api={api}
        pythonPath={pythonPath}
        matchDataPath={worldJsonPath}
        ollamaStatus={ollamaStatus}
        currentVideoName={selectedFile?.name || null}
        analysisLoaded={!!worldData}
        videoPath={selectedFile?.path || null}
        worldData={worldData}
        analysisTab={analysisTab}
        onAnalysisTabChange={setAnalysisTab}
        onSeek={seekVideoTo}
        rootFolder={rootFolder}
        onSelectVideo={handleSelectFile}
        onPickFolder={handlePickFolder}
      />

      {/* Error Toast */}
      {error && (
        <div
          className="alert error"
          style={{
            position: 'fixed',
            bottom: 220,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 1000,
            maxWidth: '80%',
          }}
          onClick={() => setError('')}
        >
          {error}
        </div>
      )}
    </div>
  );
}
