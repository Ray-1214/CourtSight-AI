import { app, BrowserWindow, shell, ipcMain, dialog } from 'electron';
import path from 'node:path';
import url from 'node:url';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { readFile } from 'node:fs/promises';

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
    const child = spawn(cmd, args.filter(Boolean), { shell: false });
    let stdout = '';
    let stderr = '';

    child.stdout.on('data', (d) => {
      stdout += d.toString();
    });
    child.stderr.on('data', (d) => {
      stderr += d.toString();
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

app.whenReady().then(() => {
  createWindow();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
