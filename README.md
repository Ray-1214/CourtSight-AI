# CourtSight-AI (v1.0)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![Electron](https://img.shields.io/badge/Electron-React-cyan)](https://www.electronjs.org/)
[![YOLO](https://img.shields.io/badge/AI-YOLOv8%2F11-green)](https://github.com/ultralytics/ultralytics)
[![Download](https://img.shields.io/badge/Download-Latest_Release-success)](https://github.com/Ray-1214/CourtSight-AI/releases)

**[English](#en) | [中文](#zh)**

---

<div id="en"></div>

## 🎾 Project Overview

**CourtSight-AI** is a high-performance desktop application designed to analyze tennis match footage using Computer Vision and Deep Learning. By combining a **React + Electron** frontend with a robust **Python (YOLO + OpenCV)** backend, this tool provides automated insights into player movement, ball trajectory, and game statistics.

This project aims to bridge the gap between professional analytics and amateur coaching by providing accessible, automated video analysis.

### 🚀 Key Features

Based on current analysis capabilities:

1.  **Serve & Strategy Analysis**:
    *   **Landing Point Detection**: Automatically maps serve landing coordinates (x, y).
    *   **Advantage Analysis**: Evaluates serve effectiveness based on speed and placement.
2.  **Shot Quality & Depth**:
    *   **Depth Distribution**: Classifies shots into Front, Mid, and Back court zones.
    *   **State Classification**: Identifies Attack, Defense, or Rally states.
3.  **Speed & Rally Metrics**:
    *   **Ball Speed Estimation**: Calculates average and peak speeds (km/h or m/s).
    *   **Shot Count**: Tracks rally length and identifies the decisive shot.
4.  **🤖 AI Coach (VLM)**:
    *   **Video Analysis**: Directly analyze match footage using Vision-Language Models.
    *   **Interactive Q&A**: Ask questions about technique, tactics, and get personalized feedback.
    *   **Powered by Ollama**: Uses local qwen3-vl model for privacy and speed.
5.  **Automated Pipeline**:
    *   Designed to process full match videos (e.g., 3 hours) with batch processing capabilities.

---

## ⚠️ Technical Challenges & Constraints

While the system performs robust 2D analysis, we acknowledge specific limitations due to the current hardware setup. These are active areas of research for future versions.

### 1. The Monocular Vision Constraint (Single Camera)
The primary bottleneck of the current system is the reliance on **single-view broadcast footage** (usually from the back of the court).
*   **Lack of Depth Perception**: Without a side-view camera or stereoscopic setup, true 3D trajectory reconstruction is mathematically constrained.
*   **Occlusion**: When players obstruct the camera's view of the ball or contact point, tracking continuity is interrupted.

### 2. Homography & Planar Projection Limitations
We utilize **Homography Matrix** transformation to map video pixels to real-world court coordinates.
*   **The "Flat Plane" Assumption**: Homography assumes all points lie on a 2D plane (the ground).
*   **Parallax Error**: When the ball is in the air (e.g., a high lob or serve), its projection onto the 2D court map becomes distorted. The higher the ball, the larger the error between its "projected" position and its actual "ground" position.
*   **Impact**: This limits our ability to perfectly analyze ball height and precise 3D impact points without multi-view triangulation.

---

## 🔮 Future Roadmap & Research Goals

We are actively working towards **v4.0** with the following objectives:

*   **🎥 Multi-Camera Setup**: Integrating **side-view cameras** to solve the homography depth issue, enabling true 3D ball tracking and precise bounce detection.
*   **🏃 Biomechanics & Pose Estimation**:
    *   Integrating **OpenPose / MediaPipe** to analyze joint sequences.
    *   Calculating racket head angular velocity and split-step reaction times.
*   **🤖 AI Tactical Coach**:
    *   Embedding an LLM (Large Language Model) to act as a virtual coach.
    *   Users can discuss tactics, ask for improvement plans, and analyze "Expected Point Value (EPV)" based on the visual data.
*   **⚡ Advanced Metrics**:
    *   **Pressure Index**: Correlating opponent depth with your movement speed.
    *   **Reaction Time**: Measuring the milliseconds between ball impact and opponent's split-step.

---

## 🛠️ Installation & Setup

### 📥 Quick Download (For Users)
If you just want to use the app without modifying the code:
1.  Go to the **[Releases Page](https://github.com/Ray-1214/CourtSight-AI/releases)**.
2.  Download the latest installer (`.exe` file).
3.  Run the installer to set up the application on your desktop.
4.  **Important**: You still need to set up the Python environment below for the AI analysis to work.

### Prerequisites

To ensure a stable Python environment for Deep Learning (PyTorch/YOLO), we **strongly recommend** using **Miniforge**.

*   **Download Miniforge**: [https://github.com/conda-forge/miniforge](https://github.com/conda-forge/miniforge)
    *   *Why Miniforge?* It handles library dependencies (especially for GPU acceleration) much better than standard pip on Windows and macOS (M1/M2/M3).

### 1. Backend Setup (Python)

We recommend using **Miniforge** to manage your Python environment, especially for GPU support.

*   **Download Miniforge**: [https://github.com/conda-forge/miniforge](https://github.com/conda-forge/miniforge)

#### Option A: GPU (CUDA 12.8) - Recommended
For users with NVIDIA GPUs.

```bash
# 1. Create environment
conda create -n tennis_env python=3.10
conda activate tennis_env

# 2. Install PyTorch with CUDA support FIRST
pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu128

# 3. Install other dependencies
pip install -r requirements.txt
```

#### Option B: CPU Only
For users without dedicated GPUs.

```bash
# 1. Create environment
conda create -n tennis_env python=3.10
conda activate tennis_env

# 2. Install PyTorch (CPU version)
pip3 install torch torchvision

# 3. Install other dependencies
pip install -r requirements-cpu.txt
```

### 2. Frontend Setup (Electron)

```bash
cd frontend
npm install
npm run dev
```

### 3. AI Coach Setup (Optional)

To enable the VLM AI Coach feature, install [Ollama](https://ollama.com/) and download the vision model:

```bash
# 1. Install Ollama from https://ollama.com/
# 2. Download the vision model
ollama pull qwen3-vl:latest

# 3. Start Ollama (runs in background)
ollama serve
```

> **Note**: The AI Coach requires 8GB+ VRAM for optimal performance. First analysis may take 2-5 minutes as the model loads.

---

<div id="zh"></div>

## 🎾 專案概述 (Project Overview)

**CourtSight-AI** 是一個結合深度學習與電腦視覺的高效能網球分析平台。透過 **React + Electron** 打造的現代化介面，以及 **Python (YOLO + OpenCV)** 強大的後端運算，本專案能自動化分析比賽影片，提供球員移動軌跡、擊球落點及各項比賽數據。

我們的目標是將職業級的數據分析技術下放，讓教練與球員能透過自動化工具進行戰術復盤。

### 🚀 主要功能 (Key Features)

基於目前的分析核心：

1.  **發球與策略分析**:
    *   **落點偵測**: 自動標記發球落點 (x, y 座標)。
    *   **優勢分析**: 結合球速與落點評估發球質量。
2.  **擊球落點與深度**:
    *   **深度分佈**: 自動將擊球分類為前場、中場、後場區域。
    *   **狀態分類**: 識別攻擊、防守或對峙 (Rally) 狀態。
3.  **球速與數據統計**:
    *   **球速估算**: 計算平均球速與最高球速。
    *   **拍數分析**: 追蹤每一分的來回拍數，並識別得分關鍵拍。
4.  **🤖 AI 教練 (VLM)**:
    *   **影片分析**: 使用視覺語言模型直接分析比賽影片。
    *   **互動問答**: 詢問技術、戰術相關問題，獲得個人化回饋。
    *   **Ollama 驅動**: 使用本機 qwen3-vl 模型，確保隱私與速度。
5.  **自動化流程**:
    *   支援長時數（如 3 小時）比賽影片的批次自動化處理。

---

## ⚠️ 技術瓶頸與限制 (Challenges & Constraints)

雖然本系統在 2D 分析上表現優異，但受限於目前的硬體與物理條件，我們面臨以下挑戰，這也是我們未來研發的重點方向。

### 1. 單目視覺的物理限制 (Monocular Vision Constraint)
目前系統主要依賴**單一視角（通常是後場轉播視角）**的影片來源。
*   **缺乏深度感知**: 在沒有側面攝影機或雙目視覺的情況下，要重建精確的 3D 空間軌跡在數學上受到極大限制。
*   **遮擋問題 (Occlusion)**: 當球員身體遮擋住球或擊球點時，追蹤的連續性會受到影響。

### 2. 單應性矩陣與平面投影 (Homography Limitations)
我們使用 **單應性矩陣 (Homography Matrix)** 將影片像素映射到真實世界的球場座標。
*   **平面假設**: Homography 假設所有物體都在同一個平面（地面）上。
*   **視差誤差 (Parallax Error)**: 當網球在空中飛行（如高吊球或發球過程）時，它並不貼地。此時將空中的球強制投影到 2D 地面上會產生視差，球的高度越高，投影誤差越大。
*   **影響**: 這導致我們目前難以精確分析「擊球高度」以及空中的精確 3D 軌跡。

---

## 🔮 未來展望 (Future Roadmap)

我們正致力於開發 **v4.0** 版本，預計包含以下突破：

*   **🎥 多鏡頭與側面視角**: 引入**側面攝影機**畫面，徹底解決 Homography 的深度誤差，實現真正的 3D 彈跳落點分析。
*   **🏃 肢體動作分析 (Pose Estimation)**:
    *   整合 **OpenPose / MediaPipe** 技術，分析身體關節序列。
    *   計算揮拍角速度、拍面方向以及啟動延遲 (Split-step)。
*   **🤖 AI 戰術教練**:
    *   內建開源 LLM 模型，擔任虛擬教練助手。
    *   使用者可與 AI 討論戰術，並根據視覺數據計算「預期得分增益 (EPV)」。
*   **⚡ 進階數據模型**:
    *   **壓迫指數 (Pressure Index)**: 綜合對手回球深度與我方移動距離計算。
    *   **反應時間**: 自動計算擊球瞬間至對手啟動的時間差。

---

## 🛠️ 安裝與設定 (Installation)

### 📥 快速下載 (一般使用者)
如果您不想修改程式碼，只想直接使用軟體：
1.  前往 **[Releases 頁面](https://github.com/Ray-1214/CourtSight-AI/releases)**。
2.  下載最新的安裝檔 (`.exe` 檔案)。
3.  執行安裝檔即可在桌面建立捷徑。
4.  **重要**：您仍然需要依照下方說明設定 Python 環境，AI 分析功能才能正常運作。

### 前置需求

為了確保深度學習環境 (PyTorch/YOLO) 的穩定性，我們**強烈建議**使用 **Miniforge** 來管理 Python 環境。

*   **下載 Miniforge**: [https://github.com/conda-forge/miniforge](https://github.com/conda-forge/miniforge)
    *   *為什麼選擇 Miniforge?* 它比標準的 Anaconda/pip 更輕量，且對 Windows 及 macOS (M1/M2/M3) 的 GPU 加速依賴套件支援度更好，能避免許多環境衝突問題。

### 1. 後端設定 (Python)

我們強烈建議使用 **Miniforge** 來管理 Python 環境，特別是為了 GPU 支援。

*   **下載 Miniforge**: [https://github.com/conda-forge/miniforge](https://github.com/conda-forge/miniforge)

#### 選項 A: GPU (CUDA 12.8) - 推薦
適用於擁有 NVIDIA 顯卡的使用者。

```bash
# 1. 建立環境
conda create -n tennis_env python=3.10
conda activate tennis_env

# 2. 優先安裝支援 CUDA 的 PyTorch
pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu128

# 3. 安裝其他依賴
pip install -r requirements.txt
```

#### 選項 B: 僅使用 CPU
適用於無獨立顯卡的使用者。

```bash
# 1. 建立環境
conda create -n tennis_env python=3.10
conda activate tennis_env

# 2. 安裝 PyTorch (CPU 版)
pip3 install torch torchvision

# 3. 安裝其他依賴
pip install -r requirements-cpu.txt
```

### 2. 前端設定 (Electron)

```bash
cd frontend
npm install
npm run dev
```

### 3. AI 教練設定 (選用)

若要啟用 VLM AI 教練功能，請安裝 [Ollama](https://ollama.com/) 並下載視覺模型：

```bash
# 1. 從 https://ollama.com/ 安裝 Ollama
# 2. 下載視覺模型
ollama pull qwen3-vl:latest

# 3. 啟動 Ollama (背景執行)
ollama serve
```

> **注意**: AI 教練建議 8GB+ 顯存以獲得最佳效能。首次分析可能需要 2-5 分鐘載入模型。

