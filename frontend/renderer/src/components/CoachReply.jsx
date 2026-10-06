import React from 'react';

function inline(text) {
    const parts = String(text).split(/(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*]+\*)/g);
    return parts.map((part, index) => {
        if (part.startsWith('**') && part.endsWith('**')) return <strong key={index}>{part.slice(2, -2)}</strong>;
        if (part.startsWith('__') && part.endsWith('__')) return <strong key={index}>{part.slice(2, -2)}</strong>;
        if (part.startsWith('`') && part.endsWith('`')) return <code key={index}>{part.slice(1, -1)}</code>;
        if (part.startsWith('*') && part.endsWith('*')) return <em key={index}>{part.slice(1, -1)}</em>;
        return part;
    });
}

function parseBlocks(content) {
    const lines = String(content ?? '').replace(/\r\n?/g, '\n').split('\n');
    const blocks = [];
    let paragraph = [];
    let list = null;

    const flushParagraph = () => {
        if (paragraph.length) blocks.push({ type: 'paragraph', lines: paragraph });
        paragraph = [];
    };
    const flushList = () => {
        if (list?.items.length) blocks.push(list);
        list = null;
    };

    for (let index = 0; index < lines.length; index++) {
        const line = lines[index].trim();
        if (!line) {
            flushParagraph();
            flushList();
            continue;
        }

        if (line.startsWith('```')) {
            flushParagraph();
            flushList();
            const code = [];
            while (++index < lines.length && !lines[index].trim().startsWith('```')) code.push(lines[index]);
            blocks.push({ type: 'code', text: code.join('\n') });
            continue;
        }

        const heading = line.match(/^(#{1,4})\s+(.+)$/);
        if (heading) {
            flushParagraph();
            flushList();
            blocks.push({ type: 'heading', level: heading[1].length, text: heading[2] });
            continue;
        }

        const bullet = line.match(/^[-*•]\s+(.+)$/);
        const numbered = line.match(/^\d+[.)]\s+(.+)$/);
        if (bullet || numbered) {
            flushParagraph();
            const ordered = Boolean(numbered);
            if (list && list.ordered !== ordered) flushList();
            if (!list) list = { type: 'list', ordered, items: [] };
            list.items.push((bullet || numbered)[1]);
            continue;
        }

        if (line.startsWith('> ')) {
            flushParagraph();
            flushList();
            blocks.push({ type: 'quote', text: line.slice(2) });
            continue;
        }

        if (list && /^\s+/.test(lines[index])) {
            list.items[list.items.length - 1] += ` ${line}`;
            continue;
        }
        flushList();
        paragraph.push(line);
    }
    flushParagraph();
    flushList();
    return blocks;
}

export default function CoachReply({ content }) {
    return (
        <div className="coach-reply">
            {parseBlocks(content).map((block, index) => {
                if (block.type === 'heading') return <h3 key={index}>{inline(block.text)}</h3>;
                if (block.type === 'code') return <pre key={index}><code>{block.text}</code></pre>;
                if (block.type === 'quote') return <blockquote key={index}>{inline(block.text)}</blockquote>;
                if (block.type === 'list') {
                    const List = block.ordered ? 'ol' : 'ul';
                    return <List key={index}>{block.items.map((item, itemIndex) => <li key={itemIndex}>{inline(item)}</li>)}</List>;
                }
                return <p key={index}>{block.lines.map((line, lineIndex) => (
                    <React.Fragment key={lineIndex}>{lineIndex > 0 && <br />}{inline(line)}</React.Fragment>
                ))}</p>;
            })}
        </div>
    );
}
