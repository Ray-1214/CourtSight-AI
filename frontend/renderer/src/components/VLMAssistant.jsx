import React, { useState, useRef, useEffect } from 'react';

// Icons
const BotIcon = () => (
    <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18">
        <path d="M12 2a2 2 0 0 1 2 2c0 .74-.4 1.39-1 1.73V7h1a7 7 0 0 1 7 7h1a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1h-1v1a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-1H2a1 1 0 0 1-1-1v-3a1 1 0 0 1 1-1h1a7 7 0 0 1 7-7h1V5.73c-.6-.34-1-.99-1-1.73a2 2 0 0 1 2-2M7.5 13A2.5 2.5 0 0 0 5 15.5 2.5 2.5 0 0 0 7.5 18a2.5 2.5 0 0 0 2.5-2.5A2.5 2.5 0 0 0 7.5 13m9 0a2.5 2.5 0 0 0-2.5 2.5 2.5 2.5 0 0 0 2.5 2.5 2.5 2.5 0 0 0 2.5-2.5 2.5 2.5 0 0 0-2.5-2.5z" />
    </svg>
);

const SendIcon = () => (
    <svg viewBox="0 0 24 24" fill="currentColor" width="16" height="16">
        <path d="M2 21l21-9L2 3v7l15 2-15 2v7z" />
    </svg>
);

const ClearIcon = () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="14" height="14">
        <path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2m3 0v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6h14z" />
    </svg>
);

const VideoIcon = () => (
    <svg viewBox="0 0 24 24" fill="currentColor" width="14" height="14">
        <path d="M17 10.5V7a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3.5l4 4v-11l-4 4z" />
    </svg>
);

function ChatMessage({ message }) {
    const isUser = message.role === 'user';
    const isError = message.error;

    return (
        <div className={`chat-message ${isUser ? 'user' : 'assistant'} ${isError ? 'error' : ''}`}>
            {message.content}
        </div>
    );
}

function LoadingIndicator() {
    return (
        <div className="chat-loading">
            <div className="chat-loading-dots">
                <span></span>
                <span></span>
                <span></span>
            </div>
            <span>分析影片中...</span>
        </div>
    );
}

export default function VLMAssistant({
    api,
    pythonPath,
    matchDataPath,
    ollamaStatus,
    currentVideoName,
    analysisLoaded,
    videoPath,
    worldData,  // 分析數據
}) {
    const [messages, setMessages] = useState([
        {
            role: 'assistant',
            content: '你好！我是網球 AI 助教。🎾\n\n載入影片後，我可以直接觀看並分析：\n• 發球姿勢和技術\n• 擊球動作\n• 戰術建議\n\n💡 選擇影片後，直接輸入問題，我會分析整段影片！',
        },
    ]);
    const [input, setInput] = useState('');
    const [loading, setLoading] = useState(false);
    const [vlmServerStatus, setVlmServerStatus] = useState('offline');
    const [includeVideo, setIncludeVideo] = useState(true);  // 是否附帶影片分析
    const chatContainerRef = useRef(null);

    // Scroll to bottom when new messages arrive
    useEffect(() => {
        if (chatContainerRef.current) {
            chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
        }
    }, [messages]);

    // Check VLM server status periodically
    useEffect(() => {
        const checkStatus = async () => {
            if (!api?.vlmServerHealth) return;
            try {
                const result = await api.vlmServerHealth();
                setVlmServerStatus(result.status === 'ok' ? 'online' : result.status);
            } catch {
                setVlmServerStatus('offline');
            }
        };
        checkStatus();
        const interval = setInterval(checkStatus, 10000);
        return () => clearInterval(interval);
    }, [api]);

    // Send message with video analysis
    const handleSend = async () => {
        if (!input.trim() || loading) return;
        if (!api) {
            setMessages((prev) => [
                ...prev,
                { role: 'user', content: input },
                { role: 'assistant', content: 'API 未就緒，請稍後再試。', error: true },
            ]);
            setInput('');
            return;
        }

        const userMessage = input.trim();
        setInput('');

        // Show user message with video indicator
        const displayMessage = (includeVideo && videoPath)
            ? `🎬 [分析影片] ${userMessage}`
            : userMessage;
        setMessages((prev) => [...prev, { role: 'user', content: displayMessage }]);
        setLoading(true);

        try {
            let result;

            if (includeVideo && videoPath && api.vlmAnalyzeVideo) {
                // Use VLM server with video
                result = await api.vlmAnalyzeVideo(
                    videoPath,
                    userMessage,
                    worldData?.rally_analysis || null
                );
            } else {
                // Fallback to text-only
                result = await api.vlmAsk(userMessage, matchDataPath, pythonPath);
            }

            if (result.error) {
                setMessages((prev) => [
                    ...prev,
                    { role: 'assistant', content: result.error, error: true },
                ]);
            } else {
                setMessages((prev) => [
                    ...prev,
                    { role: 'assistant', content: result.answer || '(無回應)' },
                ]);
            }
        } catch (err) {
            setMessages((prev) => [
                ...prev,
                { role: 'assistant', content: `錯誤: ${err.message}`, error: true },
            ]);
        } finally {
            setLoading(false);
        }
    };

    const handleKeyDown = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    };

    const handleClear = () => {
        setMessages([
            {
                role: 'assistant',
                content: '對話已清除。請問有什麼我可以幫助你的？',
            },
        ]);
    };

    const getStatusColor = () => {
        if (vlmServerStatus === 'online') return '#4caf50';
        if (vlmServerStatus === 'offline') return '#f44336';
        return '#ff9800';
    };

    const getStatusText = () => {
        if (vlmServerStatus === 'online') return 'VLM 就緒';
        if (vlmServerStatus === 'offline') return 'VLM 離線';
        return 'VLM 載入中...';
    };

    return (
        <div className="right-panel">
            <div className="right-panel-header">
                <div className="right-panel-title">
                    <BotIcon />
                    Tennis Coach
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span
                        style={{
                            width: 8,
                            height: 8,
                            borderRadius: '50%',
                            background: getStatusColor(),
                        }}
                        title={getStatusText()}
                    />
                    <button
                        className="sidebar-header-btn"
                        onClick={handleClear}
                        title="清除對話"
                    >
                        <ClearIcon />
                    </button>
                </div>
            </div>

            {/* Status Bar */}
            <div style={{
                padding: '8px 12px',
                fontSize: 'var(--font-size-xs)',
                color: 'var(--vscode-text-muted)',
                borderBottom: '1px solid var(--vscode-border)',
                background: 'rgba(0,0,0,0.2)',
            }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                    <div>
                        <div>📹 {currentVideoName || '未選擇影片'}</div>
                        <div>📊 {analysisLoaded ? '分析數據已載入' : '無分析數據'}</div>
                    </div>
                    <div style={{
                        fontSize: '10px',
                        color: getStatusColor(),
                        fontWeight: 'bold',
                    }}>
                        {getStatusText()}
                    </div>
                </div>

                {/* Video toggle */}
                <label style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 6,
                    cursor: 'pointer',
                    marginTop: 4,
                    padding: '4px 8px',
                    background: includeVideo ? 'rgba(76,175,80,0.2)' : 'transparent',
                    borderRadius: 4,
                    transition: 'background 0.2s',
                }}>
                    <input
                        type="checkbox"
                        checked={includeVideo}
                        onChange={(e) => setIncludeVideo(e.target.checked)}
                        disabled={!videoPath}
                        style={{ accentColor: '#4caf50' }}
                    />
                    <VideoIcon />
                    <span>附帶影片分析</span>
                    {!videoPath && <span style={{ color: '#888' }}>(請先選擇影片)</span>}
                </label>
            </div>

            <div className="chat-container" ref={chatContainerRef}>
                {messages.map((msg, i) => (
                    <ChatMessage key={i} message={msg} />
                ))}
                {loading && <LoadingIndicator />}
            </div>

            <div className="chat-input-container">
                <textarea
                    className="chat-input"
                    placeholder={includeVideo && videoPath
                        ? "輸入問題，我會分析影片..."
                        : "輸入問題... (Enter 發送)"
                    }
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyDown}
                    rows={1}
                    disabled={loading}
                    style={includeVideo && videoPath ? { borderColor: '#4caf50' } : {}}
                />
                <button
                    className="chat-send-btn"
                    onClick={handleSend}
                    disabled={loading || !input.trim()}
                    style={includeVideo && videoPath ? { background: '#4caf50' } : {}}
                >
                    <SendIcon />
                </button>
            </div>
        </div>
    );
}
