import { app, BrowserWindow, shell, ipcMain, dialog } from 'electron';
import path from 'node:path';
import url from 'node:url';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { readFile, readdir, stat } from 'node:fs/promises';
import http from 'node:http';

// __dirname shim for ES module
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const isDev = !app.isPackaged;
// During dev, __dirname is frontend/; packaged app too. Step out to repo root.
let projectRoot;
if (isDev) {
  projectRoot = path.resolve(__dirname, '..');
} else {
  projectRoot = process.resourcesPath;
}

const defaultDataPaths = {
  world: path.join(projectRoot, 'backend', 'data', 'world_coordinate_info.json'),
  video: path.join(projectRoot, 'backend', 'data', 'video_info_generated.json'),
  outputVideo: path.join(projectRoot, 'backend', 'videos', 'output_videos', 'output_video1.mp4'),
  minicourtVideo: path.join(projectRoot, 'backend', 'videos', 'output_minicourt', 'minicourt_output_video1.mp4'),
};
const defaultPythonPath = 'C:/Users/Z0965/miniforge3/envs/tennis_env/python.exe';
const pipelineScript = path.join(projectRoot, 'backend', 'pipeline', 'main.py');

// VLM Server configuration
const vlmServerScript = path.join(projectRoot, 'backend', 'vlm', 'server.py');
const VLM_SERVER_PORT = 8765;
const VLM_SERVER_URL = `http://127.0.0.1:${VLM_SERVER_PORT}`;
let vlmServerProcess = null;

// Start VLM server
function startVlmServer() {
  if (vlmServerProcess) return;

  console.log('[VLM] Starting server...');
  vlmServerProcess = spawn(defaultPythonPath, [
    vlmServerScript,
    '--port', String(VLM_SERVER_PORT),
  ], {
    shell: false,
    env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
    stdio: ['ignore', 'pipe', 'pipe'],
  });

  vlmServerProcess.stdout.on('data', (data) => {
    console.log('[VLM]', data.toString().trim());
  });

  vlmServerProcess.stderr.on('data', (data) => {
    console.error('[VLM ERROR]', data.toString().trim());
  });

  vlmServerProcess.on('close', (code) => {
    console.log(`[VLM] Server exited with code ${code}`);
    vlmServerProcess = null;
  });

  vlmServerProcess.on('error', (err) => {
    console.error('[VLM] Failed to start:', err);
    vlmServerProcess = null;
  });
}

// Stop VLM server
function stopVlmServer() {
  if (vlmServerProcess) {
    console.log('[VLM] Stopping server...');
    vlmServerProcess.kill('SIGTERM');
    vlmServerProcess = null;
  }
}

function createWindow() {
  const win = new BrowserWindow({
    width: 1280,
    height: 800,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      webSecurity: false, // allow file:// in dev
      allowRunningInsecureContent: true,
    },
  });

  if (isDev) {
    win.loadURL('http://localhost:5173');
    win.webContents.openDevTools({ mode: 'detach' });
  } else {
    const indexPath = url.pathToFileURL(path.join(__dirname, 'dist', 'index.html')).toString();
    win.loadURL(indexPath);
  }

  win.webContents.setWindowOpenHandler(({ url: targetUrl }) => {
    shell.openExternal(targetUrl);
    return { action: 'deny' };
  });
}

// IPC: provide default data paths
ipcMain.handle('get-default-paths', () => defaultDataPaths);
ipcMain.handle('get-default-python', () => defaultPythonPath);

ipcMain.handle('path-to-file-url', (_event, absolutePath) => {
  if (typeof absolutePath !== 'string') {
    throw new Error('path must be a string');
  }
  return url.pathToFileURL(absolutePath).toString();
});

ipcMain.handle('pick-json-file', async () => {
  const res = await dialog.showOpenDialog({
    filters: [{ name: 'JSON', extensions: ['json'] }],
    properties: ['openFile'],
  });
  if (res.canceled || !res.filePaths?.length) return null;
  return res.filePaths[0];
});

ipcMain.handle('pick-video-file', async () => {
  const res = await dialog.showOpenDialog({
    filters: [{ name: 'Video', extensions: ['mp4', 'mov', 'mkv'] }],
    properties: ['openFile'],
  });
  if (res.canceled || !res.filePaths?.length) return null;
  return res.filePaths[0];
});

ipcMain.handle('pick-executable', async () => {
  const res = await dialog.showOpenDialog({
    filters: [{ name: 'Executable', extensions: ['exe'] }],
    properties: ['openFile'],
  });
  if (res.canceled || !res.filePaths?.length) return null;
  return res.filePaths[0];
});

// IPC: read JSON file from an absolute path
ipcMain.handle('read-json-file', async (_event, absolutePath) => {
  if (typeof absolutePath !== 'string') {
    throw new Error('path must be a string');
  }
  const data = await readFile(absolutePath, 'utf-8');
  return JSON.parse(data);
});

ipcMain.handle('run-pipeline', async (_event, payload = {}) => {
  const { inputPath, outputName, pythonPath } = payload;
  if (!inputPath || typeof inputPath !== 'string') {
    throw new Error('inputPath is required');
  }

  const py = pythonPath || process.env.TENNIS_PYTHON || defaultPythonPath;
  if (!py) throw new Error('Python 路徑未設定');

  const args = [pipelineScript, '--input', inputPath, '--json-out'];
  if (outputName) {
    args.push('--output-name', outputName);
  }

  const { code, stdout, stderr } = await runCommand(py, args);
  if (code !== 0) {
    throw new Error(stderr || 'Pipeline 執行失敗');
  }

  const outputs = parsePipelineJson(stdout);
  if (!outputs) {
    throw new Error('Pipeline 執行完成但未解析到輸出路徑');
  }
  return { outputs, stdout, stderr };
});

function runCommand(cmd, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args.filter(Boolean), {
      shell: false,
      env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
    });
    let stdout = '';
    let stderr = '';

    child.stdout.setEncoding('utf8');
    child.stderr.setEncoding('utf8');

    child.stdout.on('data', (d) => {
      stdout += d;
    });
    child.stderr.on('data', (d) => {
      stderr += d;
    });
    child.on('error', (err) => reject(err));
    child.on('close', (code) => resolve({ code, stdout, stderr }));
  });
}

function parsePipelineJson(stdout = '') {
  const lines = stdout.trim().split(/\r?\n/).reverse();
  const marker = lines.find((line) => line.startsWith('PIPELINE_JSON:'));
  if (!marker) return null;
  try {
    return JSON.parse(marker.replace('PIPELINE_JSON:', '').trim());
  } catch (err) {
    return null;
  }
}

// =============================================================================
// VLM Assistant IPC Handlers
// =============================================================================
const vlmAssistantScript = path.join(projectRoot, 'backend', 'vlm', 'assistant.py');

ipcMain.handle('vlm-ask', async (_event, payload = {}) => {
  const { question, matchDataPath, pythonPath: pyPath } = payload;
  if (!question || typeof question !== 'string') {
    throw new Error('question is required');
  }

  const py = pyPath || process.env.TENNIS_PYTHON || defaultPythonPath;
  if (!py) throw new Error('Python 路徑未設定');

  const args = [vlmAssistantScript, '--question', question];
  if (matchDataPath) {
    args.push('--json', matchDataPath);
  }

  const { code, stdout, stderr } = await runCommand(py, args);
  if (code !== 0) {
    // Try to extract error message
    return { error: stderr || 'VLM 執行失敗', answer: null };
  }

  // Parse the response - assistant.py prints the answer directly
  const answer = stdout.trim();
  return { error: null, answer };
});

// VLM with images (vision API)
const frameExtractorScript = path.join(projectRoot, 'backend', 'vlm', 'frame_extractor.py');

ipcMain.handle('vlm-ask-with-image', async (_event, payload = {}) => {
  const { question, images, matchDataPath, pythonPath: pyPath } = payload;
  if (!question || typeof question !== 'string') {
    throw new Error('question is required');
  }

  const py = pyPath || process.env.TENNIS_PYTHON || defaultPythonPath;
  if (!py) throw new Error('Python 路徑未設定');

  // Pass images as JSON argument
  const args = [vlmAssistantScript, '--question', question, '--vision'];
  if (matchDataPath) {
    args.push('--json', matchDataPath);
  }
  if (images && images.length > 0) {
    // Write images to temp file and pass path
    const tempFile = path.join(app.getPath('temp'), 'vlm_images.json');
    const fs = require('fs');
    fs.writeFileSync(tempFile, JSON.stringify(images), 'utf-8');
    args.push('--images-file', tempFile);
  }

  const { code, stdout, stderr } = await runCommand(py, args);
  if (code !== 0) {
    return { error: stderr || 'VLM 視覺分析失敗', answer: null };
  }

  return { error: null, answer: stdout.trim() };
});

// Extract single frame from video
ipcMain.handle('extract-frame', async (_event, payload = {}) => {
  const { videoPath, frameIndex, pythonPath: pyPath } = payload;
  if (!videoPath) throw new Error('videoPath is required');
  if (typeof frameIndex !== 'number') throw new Error('frameIndex is required');

  const py = pyPath || process.env.TENNIS_PYTHON || defaultPythonPath;
  if (!py) throw new Error('Python 路徑未設定');

  // Use inline Python to extract frame
  const script = `
import cv2
import base64
import sys
import json

video_path = sys.argv[1]
frame_idx = int(sys.argv[2])

cap = cv2.VideoCapture(video_path)
cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
ret, frame = cap.read()
cap.release()

if ret:
    _, buf = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    b64 = base64.b64encode(buf).decode('utf-8')
    print(json.dumps({'success': True, 'image': b64}))
else:
    print(json.dumps({'success': False, 'error': 'Failed to extract frame'}))
`;

  const { code, stdout, stderr } = await runCommand(py, ['-c', script, videoPath, String(frameIndex)]);
  if (code !== 0) {
    return { success: false, error: stderr || 'Frame extraction failed' };
  }

  try {
    return JSON.parse(stdout.trim());
  } catch {
    return { success: false, error: 'Failed to parse frame data' };
  }
});

// VLM Analyze Video - calls the VLM server
ipcMain.handle('vlm-analyze-video', async (_event, payload = {}) => {
  const { videoPath, question, matchData } = payload;

  if (!question) {
    return { error: 'question is required', answer: null };
  }

  return new Promise((resolve) => {
    // Build form data
    const formData = new URLSearchParams();
    formData.append('question', question);
    formData.append('max_new_tokens', '512');
    formData.append('stream', 'false');

    if (videoPath) {
      formData.append('video_path', videoPath);
    }

    if (matchData) {
      formData.append('match_data', JSON.stringify(matchData));
    }

    const postData = formData.toString();
    console.log('[VLM IPC] Sending request, video:', !!videoPath);

    const req = http.request({
      hostname: '127.0.0.1',
      port: 8765,
      path: '/analyze',
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Content-Length': Buffer.byteLength(postData),
      },
      timeout: 10 * 60 * 1000, // 10 minutes
    }, (res) => {
      let data = '';
      res.on('data', (chunk) => { data += chunk; });
      res.on('end', () => {
        console.log('[VLM IPC] Response received, status:', res.statusCode, 'length:', data.length);
        if (res.statusCode === 200) {
          try {
            const result = JSON.parse(data);
            resolve({ error: null, answer: result.text });
          } catch (e) {
            console.error('[VLM IPC] JSON parse error:', e.message);
            resolve({ error: 'JSON 解析錯誤', answer: null });
          }
        } else {
          resolve({ error: `VLM Server error (${res.statusCode}): ${data}`, answer: null });
        }
      });
    });

    req.on('error', (err) => {
      console.error('[VLM IPC] Request error:', err.message);
      resolve({ error: `VLM 請求失敗: ${err.message}`, answer: null });
    });

    req.on('timeout', () => {
      console.error('[VLM IPC] Request timeout');
      req.destroy();
      resolve({ error: 'VLM 分析超時（10分鐘），請簡化問題後重試', answer: null });
    });

    req.write(postData);
    req.end();
  });
});

// VLM Health Check - also checks VLM server
ipcMain.handle('vlm-server-health', async () => {
  try {
    const response = await fetch(`${VLM_SERVER_URL}/health`);
    if (response.ok) {
      return await response.json();
    }
    return { status: 'error', model_loaded: false };
  } catch {
    return { status: 'offline', model_loaded: false };
  }
});

ipcMain.handle('vlm-check-status', async () => {
  return new Promise((resolve) => {
    const req = http.request(
      {
        hostname: 'localhost',
        port: 11434,
        path: '/api/tags',
        method: 'GET',
        timeout: 3000,
      },
      (res) => {
        let data = '';
        res.on('data', (chunk) => (data += chunk));
        res.on('end', () => {
          try {
            const json = JSON.parse(data);
            resolve({ running: true, models: json.models || [] });
          } catch {
            resolve({ running: true, models: [] });
          }
        });
      }
    );
    req.on('error', () => resolve({ running: false, models: [] }));
    req.on('timeout', () => {
      req.destroy();
      resolve({ running: false, models: [] });
    });
    req.end();
  });
});

// =============================================================================
// File System IPC Handlers
// =============================================================================
const VIDEO_EXTENSIONS = ['.mp4', '.mov', '.mkv', '.avi', '.webm'];

ipcMain.handle('read-directory', async (_event, dirPath) => {
  if (typeof dirPath !== 'string') {
    throw new Error('dirPath must be a string');
  }

  try {
    const entries = await readdir(dirPath, { withFileTypes: true });
    const result = [];

    for (const entry of entries) {
      const fullPath = path.join(dirPath, entry.name);
      const isDir = entry.isDirectory();
      const ext = path.extname(entry.name).toLowerCase();
      const isVideo = VIDEO_EXTENSIONS.includes(ext);
      const isJson = ext === '.json';

      // Only include directories, videos, and json files
      if (isDir || isVideo || isJson) {
        let size = null;
        if (!isDir) {
          try {
            const stats = await stat(fullPath);
            size = stats.size;
          } catch { /* ignore */ }
        }
        result.push({
          name: entry.name,
          path: fullPath,
          isDirectory: isDir,
          isVideo,
          isJson,
          size,
        });
      }
    }

    // Sort: directories first, then files alphabetically
    result.sort((a, b) => {
      if (a.isDirectory && !b.isDirectory) return -1;
      if (!a.isDirectory && b.isDirectory) return 1;
      return a.name.localeCompare(b.name);
    });

    return result;
  } catch (err) {
    throw new Error(`無法讀取目錄: ${err.message}`);
  }
});

ipcMain.handle('pick-directory', async () => {
  const res = await dialog.showOpenDialog({
    properties: ['openDirectory'],
  });
  if (res.canceled || !res.filePaths?.length) return null;
  return res.filePaths[0];
});

// =============================================================================
// Analysis IPC Handlers
// =============================================================================
const serveAnalysisScript = path.join(projectRoot, 'backend', 'analysis', 'serve_analysis.py');

ipcMain.handle('run-serve-analysis', async (_event, payload = {}) => {
  const { worldJsonPath, pythonPath: pyPath } = payload;
  if (!worldJsonPath || typeof worldJsonPath !== 'string') {
    throw new Error('worldJsonPath is required');
  }

  const py = pyPath || process.env.TENNIS_PYTHON || defaultPythonPath;
  if (!py) throw new Error('Python 路徑未設定');

  const args = [serveAnalysisScript, '--json', worldJsonPath, '--output-json'];
  const { code, stdout, stderr } = await runCommand(py, args);

  if (code !== 0) {
    return { error: stderr || '分析執行失敗', data: null };
  }

  try {
    // Try to parse JSON output
    const jsonMatch = stdout.match(/ANALYSIS_JSON:(.+)/);
    if (jsonMatch) {
      return { error: null, data: JSON.parse(jsonMatch[1].trim()) };
    }
    return { error: null, data: { raw: stdout } };
  } catch {
    return { error: null, data: { raw: stdout } };
  }
});

app.whenReady().then(() => {
  // Start VLM server
  startVlmServer();

  createWindow();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on('window-all-closed', () => {
  // Stop VLM server
  stopVlmServer();

  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('quit', () => {
  // Ensure VLM server is stopped
  stopVlmServer();
});
