import React from 'react';

export default function SettingsPanel({
    pythonPath,
    onSetPythonPath,
    rootFolder,
    onSetRootFolder,
    ollamaStatus,
    onRefreshOllama,
    api
}) {
    const handlePickPython = async () => {
        if (!api) return;
        try {
            const picked = await api.pickExecutable();
            if (picked) {
                onSetPythonPath(picked);
            }
        } catch (err) {
            console.error('Failed to pick Python:', err);
        }
    };

    const handlePickFolder = async () => {
        if (!api) return;
        try {
            const picked = await api.pickDirectory();
            if (picked) {
                onSetRootFolder(picked);
            }
        } catch (err) {
            console.error('Failed to pick folder:', err);
        }
    };

    return (
        <div className="sidebar">
            <div className="sidebar-header">
                <span>SETTINGS</span>
            </div>

            <div className="settings-list">
                {/* Python Path */}
                <div className="settings-item">
                    <div className="settings-label">Python 路徑</div>
                    <div className="settings-description">
                        設定用於執行分析的 Python 環境
                    </div>
                    <div className="settings-row">
                        <input
                            type="text"
                            className="settings-input"
                            value={pythonPath || ''}
                            placeholder="尚未設定"
                            readOnly
                        />
                        <button className="settings-btn" onClick={handlePickPython}>
                            選擇
                        </button>
                    </div>
                </div>

                {/* Root Folder */}
                <div className="settings-item">
                    <div className="settings-label">影片資料夾</div>
                    <div className="settings-description">
                        預設開啟的影片目錄
                    </div>
                    <div className="settings-row">
                        <input
                            type="text"
                            className="settings-input"
                            value={rootFolder || ''}
                            placeholder="尚未設定"
                            readOnly
                        />
                        <button className="settings-btn" onClick={handlePickFolder}>
                            選擇
                        </button>
                    </div>
                </div>

                {/* Ollama Status */}
                <div className="settings-item">
                    <div className="settings-label">Ollama 狀態</div>
                    <div className="settings-description">
                        VLM 助教需要 Ollama 服務運行
                    </div>
                    <div className="settings-row" style={{ alignItems: 'center' }}>
                        <span
                            className={`status-indicator ${ollamaStatus?.running ? 'online' : 'offline'}`}
                        />
                        <span style={{ marginLeft: 8, flex: 1, fontSize: 'var(--font-size-sm)' }}>
                            {ollamaStatus?.running ? (
                                <>
                                    運行中
                                    {ollamaStatus.models?.length > 0 && (
                                        <span style={{ color: 'var(--vscode-text-muted)', marginLeft: 8 }}>
                                            ({ollamaStatus.models.length} 個模型)
                                        </span>
                                    )}
                                </>
                            ) : (
                                '未連接 - 請執行 ollama serve'
                            )}
                        </span>
                        <button className="settings-btn" onClick={onRefreshOllama}>
                            檢查
                        </button>
                    </div>
                </div>

                {/* Instructions */}
                <div className="settings-item" style={{ borderBottom: 'none' }}>
                    <div className="settings-label">快速指引</div>
                    <div
                        className="settings-description"
                        style={{
                            lineHeight: 1.6,
                            background: 'rgba(255,255,255,0.03)',
                            padding: 12,
                            borderRadius: 6,
                            marginTop: 8
                        }}
                    >
                        <p><strong>1. 設定 Python 路徑</strong>
                            <br />指向 tennis_env 環境的 python.exe</p>
                        <p style={{ marginTop: 8 }}><strong>2. 啟動 Ollama</strong>
                            <br />在終端執行 <code>ollama serve</code></p>
                        <p style={{ marginTop: 8 }}><strong>3. 開始分析</strong>
                            <br />選擇影片資料夾，點擊影片檔案開始播放</p>
                    </div>
                </div>
            </div>
        </div>
    );
}
