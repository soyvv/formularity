/**
 * Formularity Graph Visualization (V2) using D3.js + d3-dag (Sugiyama layout).
 *
 * Goals:
 * - No force simulation; use Sugiyama-style DAG layout for initial placement.
 * - Input nodes pinned to top grid; output nodes pinned to bottom grid.
 * - Input/output nodes are draggable between grid cells (snap + swap).
 * - Middle nodes use Sugiyama layout inside the non-grid region.
 * - Save/Load layout via `/api/layout/*` (module_name required in input data).
 */
(function initFormularityBus() {
    if (window.FormularityBus) return;

    const prefix = 'formularity:';
    const eventName = (name) => `${prefix}${name}`;

    window.FormularityBus = {
        emit(name, detail) {
            window.dispatchEvent(new CustomEvent(eventName(name), { detail }));
        },
        on(name, handler) {
            const wrapped = (e) => handler(e.detail, e);
            window.addEventListener(eventName(name), wrapped);
            return () => window.removeEventListener(eventName(name), wrapped);
        },
        async send(name, detail) {
            const res = await fetch('/api/event/emit', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ event: name, payload: detail }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
            return data;
        },
    };
})();

class GraphVizConfigV2 {
    static default() {
        return {
            viewport: { defaultHeight: 600 },
            node: {
                width: 160,
                height: 60,
                rx: 10,
                ry: 10,
                strokeWidth: 2,
                title: { x: 10, y: 20, fontSize: 13, fontWeight: 600, fill: '#1f1f1f' },
                info: { x: 10, y: 38, fontSize: 11, fill: '#555' },
                value: { x: 10, y: 52, fontSize: 10, fill: '#0066cc', fontWeight: 600 },
            },
            colors: {
                inputStroke: '#457b9d',
                contextStroke: '#7209b7',
                stateStroke: '#2d6a4f',
                outputStroke: '#d68c45',
                edgeStroke: '#333',
                edgeLabel: '#555',
            },
            fills: {
                input: '#edf6f9',
                context: '#f3e8ff',
                state: '#e9f5ec',
                output: '#fff4e6',
                unknown: '#f0f0f0',
            },
            grid: {
                paddingX: 30,
                inputStartY: 60,
                outputBottomPadding: 30,
                minCellWidth: 180,
                cellHeight: 80,
                extraCells: 1,
                stroke: '#d0d0d0',
                strokeWidth: 1,
                strokeDasharray: '4 4',
            },
            nonGrid: {
                margin: 12,
                gapBelowInput: 30,
                gapAboveOutput: 30,
            },
            dag: {
                // Sugiyama layout parameters. These are good initial defaults.
                // - Increasing `nodeSeparation` spreads columns.
                // - Increasing `layerSeparation` spreads layers.
                nodeSeparation: 1.0,
                layerSeparation: 1.0,
            },
            arrow: {
                id: 'arrow',
                viewBox: '0 -3 6 6',
                refX: 6,
                refY: 0,
                markerWidth: 6,
                markerHeight: 6,
                path: 'M0,-3L6,0L0,3',
            },
            edge: {
                strokeWidth: 2,
                opacity: 0.6,
                labelFontSize: 10,
                labelDy: -6,
            },
            tooltip: {
                cursorPadding: 14,
                maxJsonChars: 20000,
            },
            controls: { feedbackResetMs: 1200 },
            api: {
                saveLayoutUrl: '/api/layout/save',
                getLayoutUrl: '/api/layout/get',
            },
        };
    }
}

class GraphVisualizer {
    constructor(containerId, config = GraphVizConfigV2.default()) {
        this.containerId = containerId;
        this.config = config;
        this.svg = null;
        this.container = null;
        this.width = 0;
        this.height = 0;
        this.nodeBoxWidth = this.config.node.width;
        this.nodeBoxHeight = this.config.node.height;
        this.tooltip = null;
        this.moduleName = null;
        this._nodeData = [];
        this._updateLayout = null;
        this._saveButton = null;
        this._loadButton = null;
    }

    init() {
        const container = document.getElementById(this.containerId);
        if (!container) {
            console.error('Container not found:', this.containerId);
            return;
        }
        this.container = container;
        this.width = container.clientWidth;
        this.height = container.clientHeight || this.config.viewport.defaultHeight;

        container.innerHTML = '';
        container.style.position = 'relative';

        this.ensureControls();

        this.svg = d3.select(`#${this.containerId}`)
            .append('svg')
            .attr('width', '100%')
            .attr('height', '100%')
            .attr('viewBox', [0, 0, this.width, this.height]);

        this.ensureTooltip();
    }

    render(data) {
        if (!this.svg) this.init();
        if (!this.svg) return;

        // Recompute size on every render (tabs can hide/show containers).
        if (this.container) {
            this.width = this.container.clientWidth;
            this.height = this.container.clientHeight || this.config.viewport.defaultHeight;
            this.svg.attr('viewBox', [0, 0, this.width, this.height]);
        }

        this.svg.selectAll('*').remove();
        this.ensureTooltip();
        this.ensureControls();

        this.moduleName = data.module_name || data.moduleName || this.moduleName;
        this.updateControlButtonState();

        const nodes = (data.nodes || []).map(d => ({ ...d, _dragging: false }));
        const edges = (data.edges || []).map(d => ({ ...d }));
        this._nodeData = nodes;

        const boxWidth = this.config.node.width;
        const boxHeight = this.config.node.height;
        this.nodeBoxWidth = boxWidth;
        this.nodeBoxHeight = boxHeight;

        const inputNodes = nodes.filter(n => this.isInputNode(n));
        const outputNodes = nodes.filter(n => this.isOutputNode(n));
        const middleNodes = nodes.filter(n => !this.isInputNode(n) && !this.isOutputNode(n));

        const inputGrid = this.buildInputGrid(inputNodes.length);
        const outputGrid = this.buildOutputGrid(outputNodes.length);
        this.renderGrid(inputGrid, 'grid-layer-input');
        this.renderGrid(outputGrid, 'grid-layer-output');

        const nonGridBounds = this.computeNonGridBounds(inputGrid, outputGrid, boxWidth, boxHeight);

        // 1) Sugiyama layout for all nodes (positions interpreted as centers).
        const dagPositions = this.computeSugiyamaPositions(nodes, edges, nonGridBounds);

        // Apply middle node positions (top-left anchored).
        for (const node of middleNodes) {
            const p = dagPositions.get(node.id) || dagPositions.get(node.name);
            if (p) {
                node.x = p.x - boxWidth / 2;
                node.y = p.y - boxHeight / 2;
            } else {
                node.x = (nonGridBounds.minX + nonGridBounds.maxX) / 2;
                node.y = (nonGridBounds.minY + nonGridBounds.maxY) / 2;
            }
            node.x = this.clamp(node.x, nonGridBounds.minX, nonGridBounds.maxX);
            node.y = this.clamp(node.y, nonGridBounds.minY, nonGridBounds.maxY);
        }

        // 2) Inputs/outputs: order by dag x, then assign to centered grid cells.
        this.assignGridByDagOrder(inputNodes, inputGrid, dagPositions, 'gridIndex');
        this.assignGridByDagOrder(outputNodes, outputGrid, dagPositions, 'outputGridIndex');
        this.updateInputGridPositions(inputNodes, inputGrid);
        this.updateOutputGridPositions(outputNodes, outputGrid);

        // Arrow marker
        this.renderArrowMarker();

        // Links
        const links = edges.map(d => ({ ...d }));
        const link = this.svg.append('g')
            .attr('stroke-linecap', 'round')
            .selectAll('line')
            .data(links)
            .join('line')
            .attr('class', 'link')
            .attr('stroke', this.config.colors.edgeStroke)
            .attr('stroke-width', this.config.edge.strokeWidth)
            .attr('opacity', this.config.edge.opacity)
            .attr('marker-end', `url(#${this.config.arrow.id})`);

        const edgeLabel = this.svg.append('g')
            .selectAll('text')
            .data(links)
            .join('text')
            .attr('font-size', this.config.edge.labelFontSize)
            .attr('fill', this.config.colors.edgeLabel)
            .attr('text-anchor', 'middle')
            .text(d => d.label || '');

        // Nodes
        const nodeSel = this.svg.append('g')
            .selectAll('g')
            .data(nodes)
            .join('g')
            .attr('class', d => `node ${d.type}`)
            .call(this.drag());

        nodeSel
            .on('mouseenter', (event, d) => this.showTooltip(event, d))
            .on('mousemove', (event) => this.moveTooltip(event))
            .on('mouseleave', () => this.hideTooltip());

        nodeSel.append('rect')
            .attr('width', boxWidth)
            .attr('height', boxHeight)
            .attr('rx', this.config.node.rx)
            .attr('ry', this.config.node.ry)
            .attr('stroke-width', this.config.node.strokeWidth)
            .attr('stroke', d => this.nodeStroke(d))
            .attr('fill', d => this.nodeFill(d));

        nodeSel.append('text')
            .attr('class', 'title')
            .attr('x', this.config.node.title.x)
            .attr('y', this.config.node.title.y)
            .attr('font-size', this.config.node.title.fontSize)
            .attr('font-weight', this.config.node.title.fontWeight)
            .attr('fill', this.config.node.title.fill)
            .text(d => d.name);

        nodeSel.append('text')
            .attr('x', this.config.node.info.x)
            .attr('y', this.config.node.info.y)
            .attr('font-size', this.config.node.info.fontSize)
            .attr('fill', this.config.node.info.fill)
            .text(d => {
                if (this.isInputNode(d)) return `${d.dtype}`;
                if (d.type === 'state') return d.is_output ? '⭐ output' : 'state';
                if (d.type === 'output') return '⭐ output';
                return '';
            });

        nodeSel.append('text')
            .attr('class', 'value')
            .attr('x', this.config.node.value.x)
            .attr('y', this.config.node.value.y)
            .attr('font-size', this.config.node.value.fontSize)
            .attr('fill', this.config.node.value.fill)
            .attr('font-weight', this.config.node.value.fontWeight)
            .text(d => this.formatValue(d.value));

        const updateLayout = () => {
            link
                .attr('x1', d => this.getEdgeEndpoints(d, boxWidth, boxHeight).x1)
                .attr('y1', d => this.getEdgeEndpoints(d, boxWidth, boxHeight).y1)
                .attr('x2', d => this.getEdgeEndpoints(d, boxWidth, boxHeight).x2)
                .attr('y2', d => this.getEdgeEndpoints(d, boxWidth, boxHeight).y2);

            edgeLabel
                .attr('x', d => {
                    const e = this.getEdgeEndpoints(d, boxWidth, boxHeight);
                    return (e.x1 + e.x2) / 2;
                })
                .attr('y', d => {
                    const e = this.getEdgeEndpoints(d, boxWidth, boxHeight);
                    return (e.y1 + e.y2) / 2 + this.config.edge.labelDy;
                });

            nodeSel.attr('transform', d => `translate(${d.x}, ${d.y})`);
        };

        this._updateLayout = updateLayout;
        updateLayout();
    }

    // --- Layout (Sugiyama) ---
    computeSugiyamaPositions(nodes, edges, bounds) {
        const lib =
            globalThis.d3dag ||
            globalThis.d3Dag ||
            globalThis.d3_dag ||
            globalThis.d3;

        // d3-dag expects IDs; ensure we use `id` consistently.
        const nodeIds = new Set(nodes.map(n => n.id));
        const linksPairs = edges
            .filter(e => nodeIds.has(e.source) && nodeIds.has(e.target))
            .map(e => [e.source, e.target]);

        const width = Math.max(1, bounds.maxX - bounds.minX + this.nodeBoxWidth);
        const height = Math.max(1, bounds.maxY - bounds.minY + this.nodeBoxHeight);

        // If d3-dag isn't available, fall back to a simple layered DAG layout.
        // This keeps the UI usable even if the CDN fails to load.
        if (!lib?.sugiyama || (!lib?.dagConnect && !lib?.graphConnect)) {
            console.warn('d3-dag not found; falling back to simple layered layout');
            return this.computeFallbackDagPositions(nodes, linksPairs, bounds);
        }

        let dag = null;
        try {
            if (lib.dagConnect) {
                try {
                    dag = lib.dagConnect()(linksPairs);
                } catch (e) {
                    // Some d3-dag builds expect {source,target} objects.
                    const linksObjs = linksPairs.map(([source, target]) => ({ source, target }));
                    dag = lib.dagConnect()(linksObjs);
                }
            } else if (lib.graphConnect) {
                dag = lib.graphConnect()(linksPairs);
            }
        } catch (e) {
            console.warn('d3-dag dag construction failed; falling back', e);
            return this.computeFallbackDagPositions(nodes, linksPairs, bounds);
        }

        try {
            const layout = lib.sugiyama();
            if (layout.nodeSize) {
                layout.nodeSize([
                    this.nodeBoxWidth * this.config.dag.nodeSeparation,
                    this.nodeBoxHeight * this.config.dag.layerSeparation,
                ]);
            } else if (layout.size) {
                layout.size([width, height]);
            }

            // Prefer common sugiyama components when available.
            if (layout.layering && lib.layeringLongestPath) layout.layering(lib.layeringLongestPath());
            if (layout.decross && lib.decrossOpt) layout.decross(lib.decrossOpt());
            if (layout.coord && lib.coordCenter) layout.coord(lib.coordCenter());
            if (layout.size) layout.size([width, height]);

            layout(dag);

            const positions = new Map();
            for (const node of this.iterateDagNodes(dag)) {
                // d3-dag identifiers vary by build/version.
                const id = node?.id ?? node?.data;
                if (id === undefined || id === null) continue;
                positions.set(id, { x: bounds.minX + (node.x ?? 0), y: bounds.minY + (node.y ?? 0) });
            }

            // Guard against degenerate layouts (all nodes in one spot).
            const xs = [...positions.values()].map(p => p.x);
            const ys = [...positions.values()].map(p => p.y);
            const xSpan = (Math.max(...xs) - Math.min(...xs)) || 0;
            const ySpan = (Math.max(...ys) - Math.min(...ys)) || 0;
            if (positions.size > 1 && (xSpan < 1 || ySpan < 1)) {
                console.warn('d3-dag layout degenerate; falling back');
                return this.computeFallbackDagPositions(nodes, linksPairs, bounds);
            }

            return this.orientPositions(positions, bounds);
        } catch (e) {
            console.warn('d3-dag layout failed; falling back', e);
            return this.computeFallbackDagPositions(nodes, linksPairs, bounds);
        }
    }

    iterateDagNodes(dag) {
        // d3-dag traversal helpers have changed across versions; support common variants.
        if (!dag) return [];
        if (typeof dag.nodes === 'function') return dag.nodes();
        if (typeof dag.descendants === 'function') return dag.descendants();
        if (typeof dag.each === 'function') {
            const out = [];
            dag.each(n => out.push(n));
            return out;
        }
        if (dag[Symbol.iterator]) return dag;
        return [];
    }

    computeFallbackDagPositions(nodes, linksPairs, bounds) {
        const byId = new Map(nodes.map(n => [n.id, n]));
        const indegree = new Map(nodes.map(n => [n.id, 0]));
        const outgoing = new Map(nodes.map(n => [n.id, []]));

        for (const [s, t] of linksPairs) {
            if (!byId.has(s) || !byId.has(t)) continue;
            outgoing.get(s).push(t);
            indegree.set(t, (indegree.get(t) || 0) + 1);
        }

        const queue = [];
        for (const [id, deg] of indegree.entries()) {
            if (deg === 0) queue.push(id);
        }

        const order = [];
        while (queue.length) {
            const id = queue.shift();
            order.push(id);
            for (const nxt of outgoing.get(id) || []) {
                indegree.set(nxt, indegree.get(nxt) - 1);
                if (indegree.get(nxt) === 0) queue.push(nxt);
            }
        }

        // If cycle or disconnected, include any missing nodes.
        for (const n of nodes) {
            if (!order.includes(n.id)) order.push(n.id);
        }

        // Simple layering: assign depth by longest-path DP on topo order.
        const depth = new Map(nodes.map(n => [n.id, 0]));
        for (const id of order) {
            const d = depth.get(id) || 0;
            for (const nxt of outgoing.get(id) || []) {
                depth.set(nxt, Math.max(depth.get(nxt) || 0, d + 1));
            }
        }

        const maxDepth = Math.max(0, ...depth.values());
        const layers = Array.from({ length: maxDepth + 1 }, () => []);
        for (const id of order) {
            layers[depth.get(id)].push(id);
        }

        const spanX = Math.max(1, bounds.maxX - bounds.minX + this.nodeBoxWidth);
        const spanY = Math.max(1, bounds.maxY - bounds.minY + this.nodeBoxHeight);

        // Base fallback layout is left-right (x is layer, y is within-layer).
        // `orientPositions()` will rotate to top-down when configured.
        const layerGapX = spanX / Math.max(1, layers.length);
        const positions = new Map();

        layers.forEach((layerIds, li) => {
            const x = bounds.minX + li * layerGapX + layerGapX / 2;
            const gapY = spanY / Math.max(1, layerIds.length + 1);
            layerIds.forEach((id, idx) => {
                const y = bounds.minY + (idx + 1) * gapY;
                positions.set(id, { x, y });
            });
        });

        return this.orientPositions(positions, bounds);
    }

    orientPositions(positions, bounds) {
        // Normalize and optionally rotate the layout to match the desired direction.
        // d3-dag's coordinate system and direction can vary by version/build.
        const direction = this.config?.dag?.direction ?? 'top-down';
        if (direction === 'left-right') return this.normalizePositionsToBounds(positions, bounds);

        // Default: top-down. Rotate by swapping x/y, then normalize.
        const rotated = new Map();
        for (const [id, p] of positions.entries()) rotated.set(id, { x: p.y, y: p.x });
        return this.normalizePositionsToBounds(rotated, bounds);
    }

    normalizePositionsToBounds(positions, bounds) {
        if (!positions || positions.size === 0) return positions;
        const xs = [...positions.values()].map(p => p.x);
        const ys = [...positions.values()].map(p => p.y);
        const minX = Math.min(...xs);
        const maxX = Math.max(...xs);
        const minY = Math.min(...ys);
        const maxY = Math.max(...ys);

        const spanX = Math.max(1e-6, maxX - minX);
        const spanY = Math.max(1e-6, maxY - minY);

        // We treat positions as centers, so allow the center range to include node size.
        const targetMinX = bounds.minX;
        const targetMaxX = bounds.maxX + this.nodeBoxWidth;
        const targetMinY = bounds.minY;
        const targetMaxY = bounds.maxY + this.nodeBoxHeight;
        const targetSpanX = Math.max(1, targetMaxX - targetMinX);
        const targetSpanY = Math.max(1, targetMaxY - targetMinY);

        const normalized = new Map();
        for (const [id, p] of positions.entries()) {
            const nx = targetMinX + ((p.x - minX) / spanX) * targetSpanX;
            const ny = targetMinY + ((p.y - minY) / spanY) * targetSpanY;
            normalized.set(id, { x: nx, y: ny });
        }
        return normalized;
    }

    assignGridByDagOrder(nodes, grid, positions, indexProp) {
        if (nodes.length === 0) return;
        const indices = this.computeCenteredIndices(nodes.length, grid);
        const sorted = [...nodes].sort((a, b) => {
            const ax = (positions.get(a.id)?.x ?? positions.get(a.name)?.x ?? 0);
            const bx = (positions.get(b.id)?.x ?? positions.get(b.name)?.x ?? 0);
            return ax - bx;
        });
        sorted.forEach((node, i) => {
            node[indexProp] = indices[i];
        });
    }

    // --- Node typing ---
    isInputNode(node) { return node?.type === 'input' || node?.type === 'context'; }
    isOutputNode(node) { return node?.type === 'output' || (node?.type === 'state' && node?.is_output); }

    nodeStroke(d) {
        const c = this.config.colors;
        if (d.type === 'state' && d.is_output) return c.outputStroke;
        if (d.type === 'input') return c.inputStroke;
        if (d.type === 'context') return c.contextStroke;
        if (d.type === 'state') return c.stateStroke;
        if (d.type === 'output') return c.outputStroke;
        return '#999';
    }

    nodeFill(d) {
        const f = this.config.fills;
        if (d.type === 'input') return f.input;
        if (d.type === 'context') return f.context;
        if (d.type === 'state') return d.is_output ? f.output : f.state;
        if (d.type === 'output') return f.output;
        return f.unknown;
    }

    // --- Grids ---
    buildInputGrid(count) {
        const g = this.config.grid;
        const availableWidth = Math.max(1, this.width - g.paddingX * 2);
        const columns = Math.max(1, Math.floor(availableWidth / g.minCellWidth));
        const rows = Math.max(1, Math.ceil((count + g.extraCells) / columns));
        return {
            totalCells: columns * rows,
            columns,
            rows,
            cellWidth: availableWidth / columns,
            cellHeight: g.cellHeight,
            startX: g.paddingX,
            startY: g.inputStartY,
        };
    }

    buildOutputGrid(count) {
        const g = this.config.grid;
        const availableWidth = Math.max(1, this.width - g.paddingX * 2);
        const columns = Math.max(1, Math.floor(availableWidth / g.minCellWidth));
        const rows = Math.max(1, Math.ceil((count + g.extraCells) / columns));
        return {
            totalCells: columns * rows,
            columns,
            rows,
            cellWidth: availableWidth / columns,
            cellHeight: g.cellHeight,
            startX: g.paddingX,
            startY: this.height - g.outputBottomPadding - rows * g.cellHeight,
        };
    }

    computeNonGridBounds(inputGrid, outputGrid, boxWidth, boxHeight) {
        const ng = this.config.nonGrid;
        const inputBottom = inputGrid.startY + inputGrid.rows * inputGrid.cellHeight;
        const outputTop = outputGrid.startY;
        const minX = ng.margin;
        const maxX = Math.max(minX, this.width - boxWidth - ng.margin);
        const preferredMinY = inputBottom + ng.gapBelowInput;
        const preferredMaxY = outputTop - ng.gapAboveOutput - boxHeight;
        let minY = Math.max(ng.margin, preferredMinY);
        let maxY = Math.min(this.height - boxHeight - ng.margin, preferredMaxY);
        if (maxY < minY) {
            minY = ng.margin;
            maxY = Math.max(minY, this.height - boxHeight - ng.margin);
        }
        return { minX, maxX, minY, maxY };
    }

    renderGrid(grid, className) {
        const cells = [];
        for (let row = 0; row < grid.rows; row++) {
            for (let col = 0; col < grid.columns; col++) cells.push({ row, col });
        }

        const gridGroup = this.svg.selectAll(`.${className}`)
            .data([null])
            .join(
                enter => enter.insert('g', ':first-child').attr('class', className),
                update => update
            )
            .attr('pointer-events', 'none');

        gridGroup.selectAll('rect')
            .data(cells)
            .join('rect')
            .attr('x', d => grid.startX + d.col * grid.cellWidth)
            .attr('y', d => grid.startY + d.row * grid.cellHeight)
            .attr('width', grid.cellWidth)
            .attr('height', grid.cellHeight)
            .attr('fill', 'none')
            .attr('stroke', this.config.grid.stroke)
            .attr('stroke-width', this.config.grid.strokeWidth)
            .attr('stroke-dasharray', this.config.grid.strokeDasharray);
    }

    computeCenteredIndices(count, grid) {
        const indices = [];
        for (let i = 0; i < count; i++) {
            const row = Math.floor(i / grid.columns);
            const rowStart = row * grid.columns;
            const remaining = count - rowStart;
            const rowCount = Math.max(0, Math.min(grid.columns, remaining));
            const startCol = Math.floor((grid.columns - rowCount) / 2);
            const col = i - rowStart;
            indices.push(rowStart + startCol + col);
        }
        return indices;
    }

    getGridPosition(index, grid) {
        const col = index % grid.columns;
        const row = Math.floor(index / grid.columns);
        const xInset = Math.max(0, (grid.cellWidth - this.nodeBoxWidth) / 2);
        const yInset = Math.max(0, (grid.cellHeight - this.nodeBoxHeight) / 2);
        return {
            x: grid.startX + col * grid.cellWidth + xInset,
            y: grid.startY + row * grid.cellHeight + yInset,
        };
    }

    snapToGridPosition(x, y, grid) {
        const centerX = x + this.nodeBoxWidth / 2;
        const centerY = y + this.nodeBoxHeight / 2;
        const col = Math.round((centerX - (grid.startX + grid.cellWidth / 2)) / grid.cellWidth);
        const row = Math.round((centerY - (grid.startY + grid.cellHeight / 2)) / grid.cellHeight);
        const clampedCol = Math.max(0, Math.min(grid.columns - 1, col));
        const clampedRow = Math.max(0, Math.min(grid.rows - 1, row));
        const index = clampedRow * grid.columns + clampedCol;
        const clampedIndex = Math.max(0, Math.min(grid.totalCells - 1, index));
        return { index: clampedIndex, position: this.getGridPosition(clampedIndex, grid) };
    }

    updateInputGridPositions(inputNodes, grid) {
        inputNodes.forEach(node => {
            const pos = this.getGridPosition(node.gridIndex, grid);
            node.x = pos.x;
            node.y = pos.y;
        });
    }

    updateOutputGridPositions(outputNodes, grid) {
        outputNodes.forEach(node => {
            const pos = this.getGridPosition(node.outputGridIndex, grid);
            node.x = pos.x;
            node.y = pos.y;
        });
    }

    // --- Arrow / edges ---
    renderArrowMarker() {
        const arrow = this.config.arrow;
        this.svg.append('defs').selectAll('marker')
            .data([arrow.id])
            .join('marker')
            .attr('id', arrow.id)
            .attr('viewBox', arrow.viewBox)
            .attr('refX', arrow.refX)
            .attr('refY', arrow.refY)
            .attr('markerWidth', arrow.markerWidth)
            .attr('markerHeight', arrow.markerHeight)
            .attr('orient', 'auto')
            .append('path')
            .attr('d', arrow.path)
            .attr('fill', this.config.colors.edgeStroke);
    }

    getEdgeEndpoints(edge, boxWidth, boxHeight) {
        const padding = 3;
        const s = this.findNode(edge.source);
        const t = this.findNode(edge.target);
        const sx = (s?.x ?? 0) + boxWidth / 2;
        const sy = (s?.y ?? 0) + boxHeight / 2;
        const tx = (t?.x ?? 0) + boxWidth / 2;
        const ty = (t?.y ?? 0) + boxHeight / 2;

        const source = this.rectBoundaryPoint(sx, sy, tx, ty, boxWidth / 2, boxHeight / 2, padding);
        const target = this.rectBoundaryPoint(tx, ty, sx, sy, boxWidth / 2, boxHeight / 2, padding);
        return { x1: source.x, y1: source.y, x2: target.x, y2: target.y };
    }

    rectBoundaryPoint(cx, cy, px, py, halfW, halfH, padding) {
        const dx = px - cx;
        const dy = py - cy;
        if (dx === 0 && dy === 0) return { x: cx, y: cy };
        const scale = 1 / Math.max(Math.abs(dx) / halfW, Math.abs(dy) / halfH);
        let x = cx + dx * scale;
        let y = cy + dy * scale;
        const len = Math.sqrt(dx * dx + dy * dy);
        const ux = dx / len;
        const uy = dy / len;
        x += ux * padding;
        y += uy * padding;
        return { x, y };
    }

    findNode(nameOrId) {
        return (this._nodeData || []).find(n => n.id === nameOrId || n.name === nameOrId);
    }

    // --- Controls / layout persistence ---
    ensureControls() {
        if (!this.container) return;

        if (!window.__formularity_graph_controls_style__) {
            const style = document.createElement('style');
            style.textContent = `
                .formularity-graph-controls {
                    position: absolute;
                    top: 10px;
                    right: 10px;
                    display: flex;
                    gap: 8px;
                    z-index: 20;
                }
                .formularity-graph-controls button {
                    appearance: none;
                    border: 1px solid rgba(0, 0, 0, 0.15);
                    background: rgba(255, 255, 255, 0.9);
                    border-radius: 10px;
                    padding: 6px 10px;
                    font-size: 12px;
                    font-weight: 600;
                    cursor: pointer;
                    box-shadow: 0 8px 18px rgba(0, 0, 0, 0.10);
                    backdrop-filter: blur(4px);
                }
                .formularity-graph-controls button:disabled {
                    opacity: 0.55;
                    cursor: not-allowed;
                }
            `;
            document.head.appendChild(style);
            window.__formularity_graph_controls_style__ = true;
        }

        let controls = this.container.querySelector('.formularity-graph-controls');
        if (!controls) {
            controls = document.createElement('div');
            controls.className = 'formularity-graph-controls';
            this.container.appendChild(controls);
        }

        if (!this._saveButton) {
            this._saveButton = document.createElement('button');
            this._saveButton.type = 'button';
            this._saveButton.textContent = 'Save Layout';
            this._saveButton.addEventListener('click', () => void this.saveLayout());
            controls.appendChild(this._saveButton);
        }

        if (!this._loadButton) {
            this._loadButton = document.createElement('button');
            this._loadButton.type = 'button';
            this._loadButton.textContent = 'Load Layout';
            this._loadButton.addEventListener('click', () => void this.loadLayout());
            controls.appendChild(this._loadButton);
        }
    }

    updateControlButtonState() {
        if (this._saveButton) this._saveButton.disabled = !this.moduleName;
        if (this._loadButton) this._loadButton.disabled = !this.moduleName;
    }

    getCurrentLayout() {
        const layout = [];
        for (const node of this._nodeData || []) {
            if (!node?.name) continue;
            if (this.isInputNode(node)) {
                if (node.gridIndex === undefined || node.gridIndex === null) continue;
                layout.push({ node_name: node.name, position_data: { input_idx: node.gridIndex } });
                continue;
            }
            if (this.isOutputNode(node)) {
                if (node.outputGridIndex === undefined || node.outputGridIndex === null) continue;
                layout.push({ node_name: node.name, position_data: { output_idx: node.outputGridIndex } });
                continue;
            }
            if (node.x === undefined || node.y === undefined) continue;
            layout.push({ node_name: node.name, position_data: { x: Math.round(node.x), y: Math.round(node.y) } });
        }
        return layout;
    }

    async saveLayout() {
        if (!this.moduleName || !this._saveButton) return;
        const originalText = this._saveButton.textContent;
        this._saveButton.disabled = true;
        this._saveButton.textContent = 'Saving...';
        try {
            const payload = { module_name: this.moduleName, layout: this.getCurrentLayout() };
            const res = await fetch(this.config.api.saveLayoutUrl, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok || !data.success) throw new Error(data.error || `HTTP ${res.status}`);
            this._saveButton.textContent = 'Saved';
            window.FormularityBus?.emit('layout:saved', { module_name: this.moduleName });
        } catch (e) {
            console.error('Save layout failed:', e);
            this._saveButton.textContent = 'Save Failed';
        } finally {
            window.setTimeout(() => {
                if (!this._saveButton) return;
                this._saveButton.textContent = originalText;
                this._saveButton.disabled = !this.moduleName;
            }, this.config.controls.feedbackResetMs);
        }
    }

    async loadLayout() {
        if (!this.moduleName || !this._loadButton) return;
        const originalText = this._loadButton.textContent;
        this._loadButton.disabled = true;
        this._loadButton.textContent = 'Loading...';
        try {
            const res = await fetch(this.config.api.getLayoutUrl, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ module_name: this.moduleName }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok || !data.success) throw new Error(data.error || `HTTP ${res.status}`);
            const layoutItems = data.layout?.layout ?? data.layout ?? [];
            if (!Array.isArray(layoutItems)) throw new Error('Invalid layout payload from server');
            this.applyLayout(layoutItems);
            this._loadButton.textContent = 'Loaded';
            window.FormularityBus?.emit('layout:loaded', { module_name: this.moduleName });
        } catch (e) {
            console.error('Load layout failed:', e);
            this._loadButton.textContent = 'Load Failed';
        } finally {
            window.setTimeout(() => {
                if (!this._loadButton) return;
                this._loadButton.textContent = originalText;
                this._loadButton.disabled = !this.moduleName;
            }, this.config.controls.feedbackResetMs);
        }
    }

    applyLayout(layoutItems) {
        const nodes = this._nodeData || [];
        const byName = new Map(nodes.map(n => [n.name, n]));
        for (const item of layoutItems) {
            const nodeName = item?.node_name;
            const pos = item?.position_data;
            if (!nodeName || !pos) continue;
            const node = byName.get(nodeName);
            if (!node) continue;
            if (pos.input_idx !== undefined && pos.input_idx !== null) node.gridIndex = pos.input_idx;
            if (pos.output_idx !== undefined && pos.output_idx !== null) node.outputGridIndex = pos.output_idx;
            if (pos.x !== undefined && pos.y !== undefined) { node.x = pos.x; node.y = pos.y; }
        }

        const inputNodes = nodes.filter(n => this.isInputNode(n));
        const outputNodes = nodes.filter(n => this.isOutputNode(n));
        const middleNodes = nodes.filter(n => !this.isInputNode(n) && !this.isOutputNode(n));

        const inputGrid = this.buildInputGrid(inputNodes.length);
        const outputGrid = this.buildOutputGrid(outputNodes.length);
        const nonGridBounds = this.computeNonGridBounds(inputGrid, outputGrid, this.nodeBoxWidth, this.nodeBoxHeight);

        this.normalizeGridAssignments(inputNodes, inputGrid, 'gridIndex');
        this.normalizeGridAssignments(outputNodes, outputGrid, 'outputGridIndex');
        this.updateInputGridPositions(inputNodes, inputGrid);
        this.updateOutputGridPositions(outputNodes, outputGrid);

        middleNodes.forEach(n => {
            if (n.x === undefined || n.y === undefined) return;
            n.x = this.clamp(n.x, nonGridBounds.minX, nonGridBounds.maxX);
            n.y = this.clamp(n.y, nonGridBounds.minY, nonGridBounds.maxY);
        });

        this._updateLayout?.();
    }

    normalizeGridAssignments(nodes, grid, indexProp) {
        const total = grid.totalCells;
        const used = new Set();
        nodes.forEach(node => {
            let idx = node[indexProp];
            if (idx === undefined || idx === null || Number.isNaN(idx)) {
                const snap = this.snapToGridPosition(node.x ?? 0, node.y ?? 0, grid);
                idx = snap.index;
            }
            idx = Math.max(0, Math.min(total - 1, Math.floor(idx)));
            if (used.has(idx)) idx = this.findNearestFreeIndex(idx, used, total);
            used.add(idx);
            node[indexProp] = idx;
        });
    }

    findNearestFreeIndex(start, used, total) {
        if (!used.has(start)) return start;
        for (let delta = 1; delta < total; delta++) {
            const left = start - delta;
            const right = start + delta;
            if (left >= 0 && !used.has(left)) return left;
            if (right < total && !used.has(right)) return right;
        }
        return start;
    }

    // --- Dragging ---
    drag() {
        const dragStarted = (event, d) => {
            d._dragging = true;
        };

        const dragged = (event, d) => {
            const maxX = this.width - this.nodeBoxWidth;
            const maxY = this.height - this.nodeBoxHeight;
            d.x = this.clamp(event.x, 0, maxX);
            d.y = this.clamp(event.y, 0, maxY);
            this._updateLayout?.();
        };

        const dragEnded = (event, d) => {
            if (this.isInputNode(d)) {
                const inputNodes = this._nodeData.filter(n => this.isInputNode(n));
                const grid = this.buildInputGrid(inputNodes.length);
                const snap = this.snapToGridPosition(d.x, d.y, grid);
                const targetIndex = snap.index;
                const occupying = inputNodes.find(n => n.gridIndex === targetIndex);
                if (occupying && occupying !== d) {
                    const tmp = d.gridIndex;
                    d.gridIndex = targetIndex;
                    occupying.gridIndex = tmp;
                } else {
                    d.gridIndex = targetIndex;
                }
                this.updateInputGridPositions(inputNodes, grid);
                d._dragging = false;
                this._updateLayout?.();
                window.FormularityBus?.emit('node:moved', {
                    module_name: this.moduleName,
                    node_name: d.name,
                    position_data: { input_idx: d.gridIndex },
                });
                return;
            }

            if (this.isOutputNode(d)) {
                const outputNodes = this._nodeData.filter(n => this.isOutputNode(n));
                const grid = this.buildOutputGrid(outputNodes.length);
                const snap = this.snapToGridPosition(d.x, d.y, grid);
                const targetIndex = snap.index;
                const occupying = outputNodes.find(n => n.outputGridIndex === targetIndex);
                if (occupying && occupying !== d) {
                    const tmp = d.outputGridIndex;
                    d.outputGridIndex = targetIndex;
                    occupying.outputGridIndex = tmp;
                } else {
                    d.outputGridIndex = targetIndex;
                }
                this.updateOutputGridPositions(outputNodes, grid);
                d._dragging = false;
                this._updateLayout?.();
                window.FormularityBus?.emit('node:moved', {
                    module_name: this.moduleName,
                    node_name: d.name,
                    position_data: { output_idx: d.outputGridIndex },
                });
                return;
            }

            d._dragging = false;
            this._updateLayout?.();
            window.FormularityBus?.emit('node:moved', {
                module_name: this.moduleName,
                node_name: d.name,
                position_data: { x: Math.round(d.x ?? 0), y: Math.round(d.y ?? 0) },
            });
        };

        return d3.drag().on('start', dragStarted).on('drag', dragged).on('end', dragEnded);
    }

    // --- Tooltip ---
    ensureTooltip() {
        if (!window.__formularity_tooltip_style__) {
            const style = document.createElement('style');
            style.textContent = `
                #formularity-graph-tooltip {
                    position: fixed;
                    z-index: 9999;
                    display: none;
                    pointer-events: none;
                    background: rgba(18, 18, 18, 0.94);
                    color: #fff;
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    border-radius: 10px;
                    padding: 10px 12px;
                    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.25);
                    font-size: 12px;
                    line-height: 1.35;
                    max-width: 520px;
                }
                #formularity-graph-tooltip .tt-title { font-weight: 700; font-size: 13px; margin-bottom: 6px; }
                #formularity-graph-tooltip .tt-row { opacity: 0.92; margin: 2px 0; }
                #formularity-graph-tooltip .tt-key { opacity: 0.75; }
                #formularity-graph-tooltip pre {
                    margin: 6px 0 0 0;
                    padding: 8px 10px;
                    background: rgba(255, 255, 255, 0.08);
                    border-radius: 8px;
                    max-height: 240px;
                    overflow: auto;
                    white-space: pre-wrap;
                    word-break: break-word;
                    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
                    font-size: 11px;
                }
            `;
            document.head.appendChild(style);
            window.__formularity_tooltip_style__ = true;
        }
        if (this.tooltip) return;
        const el = document.getElementById('formularity-graph-tooltip');
        this.tooltip = el ? d3.select(el) : d3.select('body').append('div').attr('id', 'formularity-graph-tooltip');
    }

    escapeHtml(text) {
        return String(text)
            .replaceAll('&', '&amp;')
            .replaceAll('<', '&lt;')
            .replaceAll('>', '&gt;')
            .replaceAll('"', '&quot;')
            .replaceAll("'", '&#039;');
    }

    hasDisplayValue(value) {
        if (value === undefined || value === null) return false;
        if (typeof value === 'string') return value.trim() !== '';
        if (Array.isArray(value)) return value.length > 0;
        if (typeof value === 'object') return Object.keys(value).length > 0;
        return true;
    }

    formatValue(value) {
        if (!this.hasDisplayValue(value)) return '';
        if (Array.isArray(value)) {
            const s = JSON.stringify(value);
            return s.length > 20 ? s.substring(0, 20) + '...]' : s;
        }
        if (typeof value === 'object') {
            const s = JSON.stringify(value);
            return s.length > 20 ? s.substring(0, 20) + '...}' : s;
        }
        if (typeof value === 'number') return value % 1 === 0 ? value.toString() : value.toFixed(2);
        const s = String(value);
        return s.length > 20 ? s.substring(0, 20) + '...' : s;
    }

    tooltipContent(d) {
        const rows = [];
        rows.push(`<div class="tt-title">${this.escapeHtml(d.name ?? d.id ?? '')}</div>`);
        if (d.type) rows.push(`<div class="tt-row"><span class="tt-key">type</span>: ${this.escapeHtml(d.type)}</div>`);
        if (d.dtype) rows.push(`<div class="tt-row"><span class="tt-key">dtype</span>: ${this.escapeHtml(d.dtype)}</div>`);
        if (d.description) rows.push(`<div class="tt-row"><span class="tt-key">desc</span>: ${this.escapeHtml(d.description)}</div>`);
        if (d.type === 'state' && Array.isArray(d.inputs) && d.inputs.length) {
            rows.push(`<div class="tt-row"><span class="tt-key">inputs</span>: ${this.escapeHtml(d.inputs.join(', '))}</div>`);
        }
        if (d.is_output) rows.push(`<div class="tt-row"><span class="tt-key">output</span>: true</div>`);
        if (this.hasDisplayValue(d.value)) {
            if (typeof d.value === 'object') {
                let jsonText = '';
                try { jsonText = JSON.stringify(d.value, null, 2); } catch { jsonText = String(d.value); }
                const maxChars = this.config.tooltip.maxJsonChars;
                if (jsonText.length > maxChars) jsonText = jsonText.slice(0, maxChars) + '\n...';
                rows.push(`<div class="tt-row"><span class="tt-key">value</span>:</div>`);
                rows.push(`<pre>${this.escapeHtml(jsonText)}</pre>`);
            } else {
                rows.push(`<div class="tt-row"><span class="tt-key">value</span>: ${this.escapeHtml(this.formatValue(d.value))}</div>`);
            }
        }
        return rows.join('');
    }

    showTooltip(event, d) {
        if (!this.tooltip) return;
        this.tooltip.html(this.tooltipContent(d)).style('display', 'block');
        this.moveTooltip(event);
    }

    moveTooltip(event) {
        if (!this.tooltip) return;
        const padding = this.config.tooltip.cursorPadding;
        const tooltipEl = this.tooltip.node();
        const w = tooltipEl?.offsetWidth ?? 0;
        const h = tooltipEl?.offsetHeight ?? 0;
        let x = event.clientX + padding;
        let y = event.clientY + padding;
        if (x + w + padding > window.innerWidth) x = event.clientX - w - padding;
        if (y + h + padding > window.innerHeight) y = event.clientY - h - padding;
        this.tooltip.style('left', `${x}px`).style('top', `${y}px`);
    }

    hideTooltip() {
        if (!this.tooltip) return;
        this.tooltip.style('display', 'none');
    }

    // --- Value updates ---
    updateValues(values) {
        if (!this.svg) return;
        if (!values || typeof values !== 'object') return;
        this.svg.selectAll('.node')
            .each(function (d) {
                if (Object.prototype.hasOwnProperty.call(values, d.name)) d.value = values[d.name];
            })
            .select('.value')
            .text(d => this.formatValue(d.value));
    }

    resizeToContainer() {
        if (!this.svg || !this.container) return;
        const w = this.container.clientWidth;
        const h = this.container.clientHeight || this.config.viewport.defaultHeight;
        if (w > 0) this.width = w;
        if (h > 0) this.height = h;
        this.svg.attr('viewBox', [0, 0, this.width, this.height]);
        this._updateLayout?.();
    }

    // --- Utils ---
    clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
}

// Exports for NiceGUI usage
window.GraphVizConfigV2 = GraphVizConfigV2;
window.GraphVisualizer = GraphVisualizer;

(function initFormularityGraphApp() {
    if (window.FormularityGraphApp) return;

    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const containerIdFor = (moduleName) => `graph-${moduleName}`;
    const moduleFromContainerId = (id) => (id && id.startsWith('graph-') ? id.slice('graph-'.length) : null);
    const isContainerReady = (container) => {
        if (!container) return false;
        if (container.offsetParent === null) return false; // hidden
        return container.clientWidth > 0 && container.clientHeight > 0;
    };

    class FormularityGraphAppController {
        constructor() {
            this.vizByModule = new Map();
            this.renderedModules = new Set();
            this.pendingValuesByModule = new Map();
            this._inflightRender = new Map();
        }

        async fetchGraph(moduleName) {
            const res = await fetch('/api/graph/get', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ module_name: moduleName }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok || data?.success === false) throw new Error(data?.error || `HTTP ${res.status}`);
            return data.graph;
        }

        getOrCreateViz(moduleName) {
            if (this.vizByModule.has(moduleName)) return this.vizByModule.get(moduleName);
            const viz = new GraphVisualizer(containerIdFor(moduleName));
            this.vizByModule.set(moduleName, viz);
            return viz;
        }

        async renderModule(moduleName, { force = false } = {}) {
            if (!moduleName) return;

            // Debounce concurrent renders per module.
            const existing = this._inflightRender.get(moduleName);
            if (existing) return existing;

            const promise = (async () => {
                const container = document.getElementById(containerIdFor(moduleName));
                for (let attempt = 0; attempt < 50; attempt++) {
                    if (typeof GraphVisualizer !== 'undefined' && isContainerReady(container)) break;
                    await sleep(50);
                }
                if (!isContainerReady(container)) return;

                const viz = this.getOrCreateViz(moduleName);

                if (this.renderedModules.has(moduleName) && !force) {
                    viz.resizeToContainer();
                    const pending = this.pendingValuesByModule.get(moduleName);
                    if (pending) {
                        viz.updateValues(pending);
                        this.pendingValuesByModule.delete(moduleName);
                    }
                    return;
                }

                const graph = await this.fetchGraph(moduleName);
                viz.render(graph);
                this.renderedModules.add(moduleName);

                const pending = this.pendingValuesByModule.get(moduleName);
                if (pending) {
                    viz.updateValues(pending);
                    this.pendingValuesByModule.delete(moduleName);
                }

                window.FormularityBus?.emit('graph:rendered', { module_name: moduleName });
            })().finally(() => {
                this._inflightRender.delete(moduleName);
            });

            this._inflightRender.set(moduleName, promise);
            return promise;
        }

        updateValues(moduleName, values) {
            if (!moduleName) return;
            const viz = this.vizByModule.get(moduleName);
            if (!viz) {
                this.pendingValuesByModule.set(moduleName, values);
                return;
            }
            viz.updateValues(values);
        }

        autoRenderVisible() {
            const containers = Array.from(document.querySelectorAll('div[id^="graph-"]'));
            const visible = containers.find(isContainerReady);
            const moduleName = moduleFromContainerId(visible?.id);
            if (moduleName) this.renderModule(moduleName);
        }
    }

    window.FormularityGraphApp = new FormularityGraphAppController();

    // When NiceGUI switches tabs, the Python side emits this event.
    window.FormularityBus?.on('tab:changed', ({ module_name }) => {
        window.FormularityGraphApp.renderModule(module_name);
    });

    // Values update after evaluation (preserve layout by updating in-place).
    window.FormularityBus?.on('values:updated', ({ module_name, values }) => {
        window.FormularityGraphApp.updateValues(module_name, values);
    });

    // Basic handshake point: allow the graph to send events back to the server if desired.
    window.FormularityBus?.on('node:moved', (detail) => {
        window.FormularityBus?.send('node:moved', detail).catch(() => {});
    });
    window.FormularityBus?.on('layout:saved', (detail) => {
        window.FormularityBus?.send('layout:saved', detail).catch(() => {});
    });
    window.FormularityBus?.on('layout:loaded', (detail) => {
        window.FormularityBus?.send('layout:loaded', detail).catch(() => {});
    });

    // Best-effort initial render in case the app doesn't emit "tab:changed" quickly enough.
    window.addEventListener('load', () => window.FormularityGraphApp.autoRenderVisible());
})();
