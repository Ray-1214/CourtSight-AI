import React, { useState, useEffect } from 'react';

// Icons
const FolderIcon = () => (
    <svg viewBox="0 0 16 16" fill="currentColor" className="file-tree-item-icon folder">
        <path d="M1.75 2.5a.25.25 0 0 0-.25.25v10.5c0 .138.112.25.25.25h12.5a.25.25 0 0 0 .25-.25v-8.5a.25.25 0 0 0-.25-.25H7.5l-1.35-1.5a.25.25 0 0 0-.186-.083H1.75z" />
    </svg>
);

const VideoIcon = () => (
    <svg viewBox="0 0 16 16" fill="currentColor" className="file-tree-item-icon video">
        <path d="M0 1a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H1a1 1 0 0 1-1-1V1zm4 0v6h8V1H4zm8 8H4v6h8V9zM1 1v2h2V1H1zm2 3H1v2h2V4zM1 7v2h2V7H1zm2 3H1v2h2v-2zm-2 3v2h2v-2H1zM15 1h-2v2h2V1zm-2 3v2h2V4h-2zm2 3h-2v2h2V7zm-2 3v2h2v-2h-2zm2 3h-2v2h2v-2z" />
    </svg>
);

const JsonIcon = () => (
    <svg viewBox="0 0 16 16" fill="currentColor" className="file-tree-item-icon json">
        <path d="M5.12 14.14c-.18 0-.33-.08-.45-.24-.12-.15-.18-.35-.18-.59v-.18c0-.48.06-.86.18-1.14.13-.29.33-.54.61-.77.28-.22.66-.43 1.14-.62-.18-.25-.29-.66-.29-1.2 0-.47.11-.85.34-1.12.23-.27.53-.4.9-.4.32 0 .58.09.78.27.2.18.29.44.29.78 0 .27-.04.48-.12.65-.08.17-.21.33-.38.49-.17.16-.4.33-.68.51-.28.19-.63.4-1.07.65.24.18.51.27.82.27.25 0 .53-.05.86-.14l.17.6c-.4.12-.78.18-1.14.18-.38 0-.7-.08-.97-.24-.27-.16-.48-.4-.64-.72a2.2 2.2 0 0 1-.23-1.04c0-.25.04-.48.11-.68.08-.2.18-.38.32-.52.14-.15.31-.27.51-.35.2-.09.43-.13.68-.13.32 0 .6.07.84.22.24.14.43.35.56.62.14.27.2.59.2.97 0 .41-.07.76-.22 1.04-.15.28-.36.5-.63.66-.28.16-.59.25-.94.25-.18 0-.35-.02-.51-.06a1.28 1.28 0 0 1-.42-.18l.02 1.62c0 .18-.06.33-.19.44-.12.11-.27.17-.46.17z" />
    </svg>
);

const ChevronIcon = ({ expanded }) => (
    <svg viewBox="0 0 16 16" fill="currentColor" className={`file-tree-item-chevron ${expanded ? 'expanded' : ''}`}>
        <path d="M6 4l4 4-4 4V4z" />
    </svg>
);

const RefreshIcon = () => (
    <svg viewBox="0 0 16 16" fill="currentColor" width="14" height="14">
        <path d="M13.451 5.609l-.579-.939-1.068.812-.076.094c-.335.415-.927 1.341-1.124 2.876l-.021.165.033.163.071.345c.024.097.044.196.063.297.186.975.048 2.366-1.1 4.039l-.126.176.122.179c.09.132.24.264.4.396l.142.105c.203.146.558.378.812.595l.1-.138c1.97-2.848 1.903-5.579 1.196-7.571l-.005-.014a6.065 6.065 0 0 0-.208-.498l1.452-1.107-.084.02zm-7.129 7.15a4.701 4.701 0 0 1-1.456-1.471c-.656-1.058-.862-2.293-.577-3.484.28-1.17.996-2.121 2.023-2.688 1.027-.567 2.249-.703 3.446-.386.316.084.622.195.912.331l-.643 1.07 3.543.426-.889-3.441-.626 1.043a6.268 6.268 0 0 0-1.202-.455c-1.522-.403-3.073-.228-4.378.493-1.305.72-2.211 1.93-2.557 3.411-.355 1.489-.139 3.04.608 4.378.387.693.893 1.296 1.49 1.78l.306-.007z" />
    </svg>
);

const FolderOpenIcon = () => (
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1" width="14" height="14">
        <path d="M3 5V13H13V5H8L6.5 3H3V5Z" />
    </svg>
);

function FileTreeItem({ item, level = 0, onSelect, selectedPath, onExpand, expandedDirs }) {
    const isExpanded = expandedDirs.has(item.path);

    const handleClick = () => {
        if (item.isDirectory) {
            onExpand(item.path);
        } else {
            onSelect(item);
        }
    };

    return (
        <div>
            <div
                className={`file-tree-item ${selectedPath === item.path ? 'selected' : ''}`}
                style={{ paddingLeft: `${8 + level * 12}px` }}
                onClick={handleClick}
            >
                {item.isDirectory && <ChevronIcon expanded={isExpanded} />}
                {!item.isDirectory && <span style={{ width: 16 }} />}
                {item.isDirectory ? <FolderIcon /> : item.isVideo ? <VideoIcon /> : <JsonIcon />}
                <span className="file-tree-item-name">{item.name}</span>
            </div>

            {item.isDirectory && isExpanded && item.children && (
                <div className="file-tree-children">
                    {item.children.map((child) => (
                        <FileTreeItem
                            key={child.path}
                            item={child}
                            level={level + 1}
                            onSelect={onSelect}
                            selectedPath={selectedPath}
                            onExpand={onExpand}
                            expandedDirs={expandedDirs}
                        />
                    ))}
                </div>
            )}
        </div>
    );
}

export default function FileTree({
    rootPath,
    onSelectFile,
    selectedPath,
    onPickFolder,
    api
}) {
    const [items, setItems] = useState([]);
    const [expandedDirs, setExpandedDirs] = useState(new Set());
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    // Load directory contents
    const loadDirectory = async (dirPath) => {
        if (!api || !dirPath) return [];
        try {
            return await api.readDirectory(dirPath);
        } catch (err) {
            console.error('Failed to read directory:', err);
            return [];
        }
    };

    // Load root directory
    useEffect(() => {
        if (!rootPath) {
            setItems([]);
            return;
        }

        setLoading(true);
        setError('');

        loadDirectory(rootPath)
            .then((entries) => {
                setItems(entries);
            })
            .catch((err) => {
                setError(err.message);
            })
            .finally(() => {
                setLoading(false);
            });
    }, [rootPath]);

    // Handle folder expansion
    const handleExpand = async (dirPath) => {
        const newExpanded = new Set(expandedDirs);

        if (newExpanded.has(dirPath)) {
            newExpanded.delete(dirPath);
        } else {
            newExpanded.add(dirPath);

            // Load children if not already loaded
            const updateItems = async (items) => {
                return Promise.all(
                    items.map(async (item) => {
                        if (item.path === dirPath && item.isDirectory && !item.children) {
                            const children = await loadDirectory(dirPath);
                            return { ...item, children };
                        }
                        if (item.children) {
                            return { ...item, children: await updateItems(item.children) };
                        }
                        return item;
                    })
                );
            };

            const updatedItems = await updateItems(items);
            setItems(updatedItems);
        }

        setExpandedDirs(newExpanded);
    };

    // Handle refresh
    const handleRefresh = async () => {
        if (!rootPath) return;
        setLoading(true);
        setExpandedDirs(new Set());
        try {
            const entries = await loadDirectory(rootPath);
            setItems(entries);
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="sidebar">
            <div className="sidebar-header">
                <span>EXPLORER</span>
                <div className="sidebar-header-actions">
                    <button className="sidebar-header-btn" onClick={handleRefresh} title="重新整理">
                        <RefreshIcon />
                    </button>
                    <button className="sidebar-header-btn" onClick={onPickFolder} title="開啟資料夾">
                        <FolderOpenIcon />
                    </button>
                </div>
            </div>

            <div className="file-tree">
                {loading && (
                    <div className="file-tree-empty">載入中...</div>
                )}

                {!loading && error && (
                    <div className="file-tree-empty" style={{ color: 'var(--vscode-error)' }}>{error}</div>
                )}

                {!loading && !error && !rootPath && (
                    <div className="file-tree-empty">
                        <p>尚未開啟資料夾</p>
                        <button
                            className="settings-btn"
                            style={{ marginTop: 12 }}
                            onClick={onPickFolder}
                        >
                            開啟資料夾
                        </button>
                    </div>
                )}

                {!loading && !error && rootPath && items.length === 0 && (
                    <div className="file-tree-empty">此資料夾為空</div>
                )}

                {!loading && !error && items.map((item) => (
                    <FileTreeItem
                        key={item.path}
                        item={item}
                        onSelect={onSelectFile}
                        selectedPath={selectedPath}
                        onExpand={handleExpand}
                        expandedDirs={expandedDirs}
                    />
                ))}
            </div>
        </div>
    );
}
