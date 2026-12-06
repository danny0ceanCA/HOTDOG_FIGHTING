(() => {
    const kit = document.querySelector('[data-share-kit]');
    if (!kit) return;
    const textarea = kit.querySelector('#kit-caption');
    const copy = kit.querySelector('[data-copy-caption]');
    const status = kit.querySelector('[role="status"]');
    copy.hidden = false;
    copy.addEventListener('click', async () => {
        try {
            await navigator.clipboard.writeText(textarea.value);
            status.textContent = 'Caption copied.';
        } catch {
            textarea.focus();
            textarea.select();
            status.textContent = 'Caption selected. Use your device’s Copy command.';
        }
    });

    const canvas = kit.querySelector('canvas');
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const ink = '#142e4b', paper = '#fffaf0', gold = '#ffcb55', red = '#a63128';
    const width = 936;
    function wrap(text) {
        const lines = [];
        let line = '';
        for (const word of text.split(/\s+/)) {
            const trial = line ? line + ' ' + word : word;
            if (ctx.measureText(trial).width <= width) {
                line = trial;
                continue;
            }
            if (line) lines.push(line);
            line = '';
            for (const ch of word) {
                if (line && ctx.measureText(line + ch).width > width) {
                    lines.push(line);
                    line = '';
                }
                line += ch;
            }
        }
        if (line) lines.push(line);
        return lines;
    }
    function drawText(text, y, height, size, font) {
        let lines, spacing;
        do {
            ctx.font = font.replace('{size}', String(size));
            lines = wrap(text);
            spacing = Math.ceil(size * 1.15);
            if (lines.length * spacing <= height) break;
            size -= 2;
        } while (size > 10);
        for (const line of lines) {
            ctx.fillText(line, 72, y);
            y += spacing;
        }
    }

    ctx.fillStyle = ink;
    ctx.fillRect(0, 0, 1080, 1080);
    ctx.fillStyle = paper;
    ctx.fillRect(12, 16, 1056, 1048);
    ctx.fillStyle = ink;
    ctx.fillRect(12, 16, 1056, 150);
    ctx.textBaseline = 'top';
    ctx.font = 'italic 900 63px Arial, sans-serif';
    ctx.fillStyle = paper;
    ctx.fillText('HOTDOG', 72, 59);
    const wordmarkWidth = ctx.measureText('HOTDOG ').width;
    ctx.fillStyle = gold;
    ctx.fillText('FIGHTING', 72 + wordmarkWidth, 59);
    ctx.fillRect(12, 166, 1056, 12);
    ctx.fillStyle = red;
    ctx.font = 'bold 32px Arial, sans-serif';
    ctx.fillText(kit.querySelector('[data-kind]').textContent.toUpperCase(), 72, 238);
    ctx.fillStyle = ink;
    drawText(kit.querySelector('[data-graphic-text]').textContent, 315, 407, 82, 'bold {size}px Georgia, serif');
    ctx.fillRect(72, 744, 110, 6);
    drawText(kit.querySelector('[data-guest]').textContent, 785, 85, 44, 'bold {size}px Arial, sans-serif');
    ctx.fillStyle = gold;
    ctx.fillRect(12, 890, 1056, 174);
    ctx.fillStyle = ink;
    drawText(kit.querySelector('[data-event-title]').textContent, 934, 100, 44, 'bold {size}px Arial, sans-serif');
    canvas.hidden = false;
    canvas.toBlob(blob => {
        if (!blob) {
            status.textContent = 'The graphic could not be created. The caption is ready to copy.';
            return;
        }
        const download = kit.querySelector('[data-download]');
        download.href = URL.createObjectURL(blob);
        download.hidden = false;
    }, 'image/png');
})();
