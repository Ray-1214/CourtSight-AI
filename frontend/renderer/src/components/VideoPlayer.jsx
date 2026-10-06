import React, { useRef, useEffect, useState, forwardRef, useImperativeHandle } from 'react';

// Icons
const PlayIcon = () => (
    <svg viewBox="0 0 16 16" fill="currentColor" width="14" height="14">
        <path d="M4 2l10 6-10 6V2z" />
    </svg>
);

const PauseIcon = () => (
    <svg viewBox="0 0 16 16" fill="currentColor" width="14" height="14">
        <path d="M3 2h4v12H3V2zm6 0h4v12H9V2z" />
    </svg>
);

const VideoPlaceholderIcon = () => (
    <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" strokeWidth="1.5" width="64" height="64">
        <rect x="4" y="8" width="40" height="32" rx="2" />
        <polygon points="20,16 32,24 20,32" fill="currentColor" stroke="none" />
    </svg>
);

function formatTime(seconds) {
    if (!seconds && seconds !== 0) return '0:00';
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
}

const VideoPlayer = forwardRef(function VideoPlayer(
    {
        mainVideoUrl,
        minicourtVideoUrl,
        showMinicourt = true,
        onTimeUpdate,
        onDurationChange,
        onPlayPause,
        currentFile,
    },
    ref
) {
    const mainVideoRef = useRef(null);
    const minicourtRef = useRef(null);

    // Local state for video playback
    const [isPlaying, setIsPlaying] = useState(false);
    const [currentTime, setCurrentTime] = useState(0);
    const [duration, setDuration] = useState(0);
    const [playbackError, setPlaybackError] = useState('');

    // Expose refs to parent
    useImperativeHandle(ref, () => ({
        mainVideo: mainVideoRef.current,
        minicourtVideo: minicourtRef.current,
    }));

    // Reset when video changes
    useEffect(() => {
        setCurrentTime(0);
        setDuration(0);
        setIsPlaying(false);
        setPlaybackError('');
    }, [mainVideoUrl]);

    // Handle play/pause
    const handlePlayPause = async () => {
        const video = mainVideoRef.current;
        if (!video || playbackError) return;

        if (isPlaying) {
            video.pause();
            minicourtRef.current?.pause();
            setIsPlaying(false);
            onPlayPause?.(false);
        } else {
            try {
                await video.play();
                minicourtRef.current?.play().catch(console.error);
                setIsPlaying(true);
                onPlayPause?.(true);
            } catch (error) {
                console.error('Video playback failed:', error);
                setPlaybackError('無法播放影片，請確認影片為 H.264 編碼的 MP4。');
            }
        }
    };

    // Handle video metadata loaded - get real duration
    const handleLoadedMetadata = (e) => {
        const videoDuration = e.currentTarget.duration;
        setDuration(videoDuration);
        onDurationChange?.(videoDuration);
    };

    // Handle time update from video
    const handleTimeUpdate = (e) => {
        const t = e.currentTarget.currentTime;
        setCurrentTime(t);
        onTimeUpdate?.(t);

        // Sync minicourt
        if (minicourtRef.current) {
            const diff = Math.abs(minicourtRef.current.currentTime - t);
            if (diff > 0.15) {
                minicourtRef.current.currentTime = t;
            }
        }
    };

    // Handle video ended
    const handleEnded = () => {
        setIsPlaying(false);
    };

    // Handle seek from slider (using seconds, not frames)
    const handleSeek = (e) => {
        const time = Number(e.target.value);
        setCurrentTime(time);

        if (mainVideoRef.current) {
            mainVideoRef.current.currentTime = time;
        }
        if (minicourtRef.current) {
            minicourtRef.current.currentTime = time;
        }
    };

    return (
        <div className="editor-area">
            {/* Tab bar */}
            <div className="editor-tabs">
                {currentFile && (
                    <div className="editor-tab active">
                        <span>🎬</span>
                        <span>{currentFile.name || 'Video'}</span>
                    </div>
                )}
                {!currentFile && (
                    <div className="editor-tab active">
                        <span>🎬</span>
                        <span>影片播放器</span>
                    </div>
                )}
            </div>

            {/* Video content */}
            <div className="video-container">
                <div className="video-grid">
                    {/* Main video */}
                    <div className="video-main">
                        {mainVideoUrl ? (
                            <video
                                ref={mainVideoRef}
                                key={mainVideoUrl}
                                src={mainVideoUrl}
                                onLoadedMetadata={handleLoadedMetadata}
                                onTimeUpdate={handleTimeUpdate}
                                onEnded={handleEnded}
                                onError={() => setPlaybackError('無法載入影片，請確認影片為 H.264 編碼的 MP4。')}
                            />
                        ) : (
                            <div className="video-placeholder">
                                <VideoPlaceholderIcon />
                                <span>選擇左側影片檔案開始播放</span>
                            </div>
                        )}
                        {playbackError && <div className="video-playback-error" role="alert">{playbackError}</div>}
                    </div>

                    {/* Mini-court */}
                    <div className={`video-minicourt ${!showMinicourt || !minicourtVideoUrl ? 'hidden' : ''}`}>
                        {minicourtVideoUrl && (
                            <video
                                ref={minicourtRef}
                                key={minicourtVideoUrl}
                                src={minicourtVideoUrl}
                                muted
                            />
                        )}
                    </div>
                </div>

                {/* Playback controls */}
                <div className="playback-controls">
                    <button
                        className="playback-btn"
                        onClick={handlePlayPause}
                        disabled={!mainVideoUrl || !!playbackError}
                    >
                        {isPlaying ? <PauseIcon /> : <PlayIcon />}
                    </button>

                    <input
                        type="range"
                        className="playback-slider"
                        min={0}
                        max={duration || 1}
                        step={0.1}
                        value={currentTime}
                        onChange={handleSeek}
                        disabled={!mainVideoUrl || !!playbackError}
                    />

                    <span className="playback-time">
                        {formatTime(currentTime)} / {formatTime(duration)}
                    </span>
                </div>
            </div>
        </div>
    );
});

export default VideoPlayer;
