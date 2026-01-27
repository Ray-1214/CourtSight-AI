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
            <span>思考中...</span>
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
}) {
    const [messages, setMessages] = useState([
        {
            role: 'assistant',
            content: '你好！我是網球 AI 助教。🎾\n\n請問有什麼網球相關問題我可以幫助你？例如：\n• 發球技巧建議\n• 戰術分析\n• 訓練計劃',
        },
    ]);
    const [input, setInput] = useState('');
    const [loading, setLoading] = useState(false);
    const chatContainerRef = useRef(null);

    // Scroll to bottom when new messages arrive
    useEffect(() => {
        if (chatContainerRef.current) {
            chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
        }
    }, [messages]);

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
        setMessages((prev) => [...prev, { role: 'user', content: userMessage }]);
        setLoading(true);

        try {
            const result = await api.vlmAsk(userMessage, matchDataPath, pythonPath);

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

    const isOnline = ollamaStatus?.running;

    return (
        <div className="right-panel">
            <div className="right-panel-header">
                <div className="right-panel-title">
                    <BotIcon />
                    Tennis Coach
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span
                        className={`status-indicator ${isOnline ? 'online' : 'offline'}`}
                        title={isOnline ? 'Ollama 運行中' : 'Ollama 未連接'}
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
                padding: '6px 12px',
                fontSize: 'var(--font-size-xs)',
                color: 'var(--vscode-text-muted)',
                borderBottom: '1px solid var(--vscode-border)',
                background: 'rgba(0,0,0,0.2)',
            }}>
                <div>📹 {currentVideoName || '未選擇影片'}</div>
                <div>📊 {analysisLoaded ? '分析數據已載入' : '無分析數據'}</div>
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
                    placeholder="輸入問題... (Enter 發送)"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyDown}
                    rows={1}
                    disabled={loading}
                />
                <button
                    className="chat-send-btn"
                    onClick={handleSend}
                    disabled={loading || !input.trim()}
                >
                    <SendIcon />
                </button>
            </div>
        </div>
    );
}
