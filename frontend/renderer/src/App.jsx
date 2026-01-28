import React, { useEffect, useRef, useState } from 'react';
import './index.css';

// Components
import ActivityBar from './components/ActivityBar';
import FileTree from './components/FileTree';
import VideoPlayer from './components/VideoPlayer';
import AnalysisPanel from './components/AnalysisPanel';
import VLMAssistant from './components/VLMAssistant';
import SettingsPanel from './components/SettingsPanel';

export default function App() {
  // API reference
  const [apiReady, setApiReady] = useState(false);

  // Panel states
  const [activePanel, setActivePanel] = useState('explorer'); // 'explorer' | 'settings'
  const [analysisTab, setAnalysisTab] = useState('rally');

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

  // Ollama status
  const [ollamaStatus, setOllamaStatus] = useState({ running: false, models: [] });

  // Loading state
  const [loading, setLoading] = useState(false);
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
          setWorldData(null);
          setWorldJsonPath('');
          console.warn('No matching analysis JSON found for:', videoName);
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

  return (
    <div className="vscode-layout">
      {/* Loading overlay */}
      {loading && (
        <div className="loading-overlay">
          處理中，請稍候...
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

      {/* Bottom Panel - Analysis */}
      <AnalysisPanel
        activeTab={analysisTab}
        onTabChange={setAnalysisTab}
        worldData={worldData}
      />

      {/* Right Panel - VLM Assistant */}
      <VLMAssistant
        api={api}
        pythonPath={pythonPath}
        matchDataPath={worldJsonPath}
        ollamaStatus={ollamaStatus}
        currentVideoName={selectedFile?.name || null}
        analysisLoaded={!!worldData}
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