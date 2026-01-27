import React, { useMemo } from 'react';

const TABS = [
    { id: 'summary', label: '總覽' },
    { id: 'serve', label: '發球分析' },
    { id: 'depth', label: '深度分析' },
    { id: 'speed', label: '速度統計' },
];

function StatCard({ label, value, hint }) {
    return (
        <div className="stat-card">
            <div className="stat-label">{label}</div>
            <div className="stat-value">{value ?? '—'}</div>
            {hint && <div className="stat-hint">{hint}</div>}
        </div>
    );
}

// Helper: Extract analysis data from worldData
function useAnalysisData(worldData) {
    return useMemo(() => {
        if (!worldData?.frames) return null;

        const frames = worldData.frames;
        const fps = worldData.metadata?.fps || 30;
        const duration = worldData.metadata?.duration || frames.length / fps;

        // Collect events
        const contacts = [];
        const allSpeeds = [];

        for (let i = 0; i < frames.length; i++) {
            const f = frames[i];
            const events = f?.events || [];

            for (const e of events) {
                if (e?.type === 'racket_contact') {
                    // Get ball position at this frame
                    const ballWorld = f?.ball?.world;
                    contacts.push({
                        frameIndex: i,
                        time: f.time || i / fps,
                        x: ballWorld?.[0],
                        y: ballWorld?.[1],
                        speed: f?.ball?.speed,
                    });
                }
            }

            // Collect speeds
            const speed = f?.ball?.speed;
            if (typeof speed === 'number' && speed > 0) {
                allSpeeds.push({ frameIndex: i, speed });
            }
        }

        // Calculate post-contact speeds (speed within 5 frames after contact)
        const contactSpeeds = [];
        for (const c of contacts) {
            const postContactSpeeds = [];
            for (let j = c.frameIndex; j < Math.min(c.frameIndex + 5, frames.length); j++) {
                const s = frames[j]?.ball?.speed;
                if (typeof s === 'number' && s > 0) {
                    postContactSpeeds.push(s);
                }
            }
            if (postContactSpeeds.length > 0) {
                contactSpeeds.push(Math.max(...postContactSpeeds));
            }
        }

        // Depth analysis (ball y-coordinate when contact happens)
        let front = 0, mid = 0, back = 0;
        for (const c of contacts) {
            const y = c.y;
            if (typeof y === 'number') {
                // Court is ~24m, net at ~12m
                // Front: 0-8m from net, Mid: 8-16m, Back: 16-24m
                const distFromNet = Math.abs(y - 12);
                if (distFromNet < 4) front++;
                else if (distFromNet < 8) mid++;
                else back++;
            }
        }

        // Serve analysis (first 2 contacts)
        const serves = contacts.slice(0, 2);
        let servesInBox = 0;
        for (const s of serves) {
            // Service box: x in [0, 4.115] or [4.115, 8.23], y in [0, 6.4] or [17.6, 24]
            const x = s.x;
            const y = s.y;
            if (typeof x === 'number' && typeof y === 'number') {
                const inBox = (y >= 0 && y <= 6.4) || (y >= 17.6 && y <= 24);
                if (inBox) servesInBox++;
            }
        }

        return {
            frames: frames.length,
            duration,
            fps,
            contacts: contacts.length,
            serves: serves.length,
            servesInBox,
            serveInRate: serves.length > 0 ? (servesInBox / serves.length * 100).toFixed(1) : 0,
            depth: { front, mid, back, total: front + mid + back },
            speeds: {
                all: allSpeeds.map(s => s.speed),
                contact: contactSpeeds,
            },
        };
    }, [worldData]);
}

function SummaryTab({ analysis }) {
    if (!analysis) {
        return <div className="file-tree-empty">載入分析數據後顯示</div>;
    }

    const avgSpeed = analysis.speeds.contact.length > 0
        ? (analysis.speeds.contact.reduce((a, b) => a + b, 0) / analysis.speeds.contact.length).toFixed(1)
        : null;
    const maxSpeed = analysis.speeds.contact.length > 0
        ? Math.max(...analysis.speeds.contact).toFixed(1)
        : null;

    return (
        <div className="stats-grid">
            <StatCard label="總幀數" value={analysis.frames} hint="Total Frames" />
            <StatCard label="時長" value={`${analysis.duration.toFixed(1)}s`} hint="Duration" />
            <StatCard label="FPS" value={analysis.fps} />
            <StatCard label="擊球次數" value={analysis.contacts} hint="Contacts" />
            <StatCard label="平均球速" value={avgSpeed ? `${avgSpeed} m/s` : null} hint="Post-Contact" />
            <StatCard label="最高球速" value={maxSpeed ? `${maxSpeed} m/s` : null} hint="Max" />
        </div>
    );
}

function ServeTab({ analysis }) {
    if (!analysis) {
        return <div className="file-tree-empty">載入分析數據後顯示</div>;
    }

    if (analysis.serves === 0) {
        return <div className="file-tree-empty">未偵測到發球事件</div>;
    }

    return (
        <div className="stats-grid">
            <StatCard label="發球次數" value={analysis.serves} />
            <StatCard label="進區次數" value={analysis.servesInBox} hint="In Box" />
            <StatCard label="進區率" value={`${analysis.serveInRate}%`} />
        </div>
    );
}

function DepthTab({ analysis }) {
    if (!analysis) {
        return <div className="file-tree-empty">載入分析數據後顯示</div>;
    }

    const { front, mid, back, total } = analysis.depth;
    const pct = (v) => total > 0 ? `${((v / total) * 100).toFixed(0)}%` : '0%';

    return (
        <div className="stats-grid">
            <StatCard label="前場" value={front} hint={pct(front)} />
            <StatCard label="中場" value={mid} hint={pct(mid)} />
            <StatCard label="後場" value={back} hint={pct(back)} />
        </div>
    );
}

function SpeedTab({ analysis }) {
    if (!analysis) {
        return <div className="file-tree-empty">載入分析數據後顯示</div>;
    }

    const speeds = analysis.speeds.contact;
    if (speeds.length === 0) {
        return <div className="file-tree-empty">未偵測到擊球速度數據</div>;
    }

    const avg = (speeds.reduce((a, b) => a + b, 0) / speeds.length).toFixed(2);
    const max = Math.max(...speeds).toFixed(2);
    const min = Math.min(...speeds).toFixed(2);
    const avgKmh = (parseFloat(avg) * 3.6).toFixed(1);
    const maxKmh = (parseFloat(max) * 3.6).toFixed(1);

    return (
        <div className="stats-grid">
            <StatCard label="平均球速" value={`${avg} m/s`} hint={`${avgKmh} km/h`} />
            <StatCard label="最高球速" value={`${max} m/s`} hint={`${maxKmh} km/h`} />
            <StatCard label="最低球速" value={`${min} m/s`} />
            <StatCard label="擊球數" value={speeds.length} hint="Post-Contact" />
        </div>
    );
}

export default function AnalysisPanel({ activeTab, onTabChange, worldData }) {
    const analysis = useAnalysisData(worldData);

    return (
        <div className="bottom-panel">
            <div className="panel-tabs">
                {TABS.map((tab) => (
                    <div
                        key={tab.id}
                        className={`panel-tab ${activeTab === tab.id ? 'active' : ''}`}
                        onClick={() => onTabChange(tab.id)}
                    >
                        {tab.label}
                    </div>
                ))}
            </div>

            <div className="panel-content">
                {activeTab === 'summary' && <SummaryTab analysis={analysis} />}
                {activeTab === 'serve' && <ServeTab analysis={analysis} />}
                {activeTab === 'depth' && <DepthTab analysis={analysis} />}
                {activeTab === 'speed' && <SpeedTab analysis={analysis} />}
            </div>
        </div>
    );
}
