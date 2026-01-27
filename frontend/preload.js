const { contextBridge, ipcRenderer } = require('electron');

try {
  contextBridge.exposeInMainWorld('api', {
    ping: () => 'pong',
    getDefaultPaths: () => ipcRenderer.invoke('get-default-paths'),
    getDefaultPython: () => ipcRenderer.invoke('get-default-python'),
    readJson: (absolutePath) => ipcRenderer.invoke('read-json-file', absolutePath),
    toFileUrl: (absolutePath) => ipcRenderer.invoke('path-to-file-url', absolutePath),
    pickJson: () => ipcRenderer.invoke('pick-json-file'),
    pickVideo: () => ipcRenderer.invoke('pick-video-file'),
    pickExecutable: () => ipcRenderer.invoke('pick-executable'),
    runPipeline: (payload) => ipcRenderer.invoke('run-pipeline', payload),

    // VLM Assistant APIs
    vlmAsk: (question, matchDataPath, pythonPath) =>
      ipcRenderer.invoke('vlm-ask', { question, matchDataPath, pythonPath }),
    vlmCheckStatus: () => ipcRenderer.invoke('vlm-check-status'),

    // File System APIs
    readDirectory: (dirPath) => ipcRenderer.invoke('read-directory', dirPath),
    pickDirectory: () => ipcRenderer.invoke('pick-directory'),

    // Analysis APIs
    runServeAnalysis: (worldJsonPath, pythonPath) =>
      ipcRenderer.invoke('run-serve-analysis', { worldJsonPath, pythonPath }),
  });
  window.__PRELOAD_READY__ = true;
} catch (err) {
  window.__PRELOAD_ERROR__ = String(err?.message || err);
  console.error('[preload] expose api failed', err);
}
