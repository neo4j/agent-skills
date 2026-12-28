# Layouts and positions

When you need this: a layout does not re-run when you expect it to, nodes do not move when you set coordinates, or you need to choose a layout.

Verification tags: **source**, **types**, **runtime** (see `SKILL.md`).

## Choosing a layout

| Data shape | `layout` | Notes |
|---|---|---|
| Generic network | `'forceDirected'` (default) | GPU physics on WebGL2; `layoutOptions.clustering`, `seedingMethod: 'box' \| 'circle'` |
| Tree / DAG | `'hierarchical'` | `layoutOptions.direction`, `packing`; runs in a `SharedWorker` (see [vite-and-bundlers](vite-and-bundlers.md)) |
| Ring | `'circular'` | `layoutOptions.sortFunction: (nodes) => nodes` |
| Your own coordinates | `'free'` | Nothing moves; use `setNodePositions` |
| Grid | `'grid'` | |
| CPU force (d3) | `'d3Force'` | |

*types*

`minFps` / `maxFps` (defaults `3` / `30`, capped `1..120`) set the presentation rate while a layout is active. *types*

## Callbacks

- `onLayoutComputing(isComputing)` fires at the start and end of an asynchronous computation, and only for `hierarchical` and `d3Force`. It **never fires for `forceDirected`** (its simulation always reports "not computing"), nor for `circular`, `grid` or `free`. Do not wait for it with those layouts; use `onLayoutDone`. *source, runtime*
- `onLayoutDone()` fires when the layout settles. Trigger `fit`, exports and screenshots from here.
- `onLayoutStep(nodes)` fires every step with `NodeWithClientPosition[]`. Registering it disables the GPU position fast path (positions must be read back to the CPU each frame), so use it only when you need per-frame positions. *source*

## When a layout re-runs, and when it does not

- `setLayout(type)` with a **different** type switches and runs the new layout. Calling it with the current type does nothing visible. *source*
- `setLayoutOptions(options)` updates the layout's options and redraws the cluster overlay when `clustering` is present. For the circular layout, changing `sortFunction` does **not** re-run the layout or fire `onLayoutDone`. *source, runtime*
- Un-pinning nodes while `forceDirected` is active does not restart a settled simulation. *runtime*
- `restart(options, true)` rebuilds NVL with merged options and keeps positions; it did not restart the simulation in the un-pin case. *runtime*

Working restarts:

```javascript
// circular with a new order
nvl.setLayout('free')
nvl.setLayoutOptions({ sortFunction: byDegree })
nvl.setLayout('circular')

// wake a settled force-directed layout
nvl.setNodePositions(nvl.getNodePositions(), true)
```

## Setting positions

- `setNodePositions(nodes, updateLayout = false)` moves nodes to the given `x` / `y`. With `updateLayout: true` the current layout continues from there. *types*
- Never set `x` / `y` on node data (`addAndUpdateElementsInGraph`, `updateElementsInGraph`, the React `nodes` prop). Positions are owned by the layout, and these properties are slated for removal from `Node`. `setNodePositions` (or the React `positions` prop) is the way to position nodes. *source*
- `pinNode(id)` / `unPinNode(ids: string[])` or `pinned: true` in node data hold nodes in place for the force-directed layout, at whatever position they currently have. Clustering forces ignore pins (see [clustering](clustering.md)). *types, runtime*
- Dragging pins. `DragNodeInteraction` (React: `onDrag` / `onDragStart` / `onDragEnd`) calls `setNodePositions` with `pinned: true` on every node it moves and never releases it, so a dragged node stays where it was dropped. Un-pin in `onDragEnd` (`unPinNode(nodes.map((n) => n.id))`, then `setNodePositions(getNodePositions(), true)`) if it should rejoin the layout. *source*
- Releasing a pin: `unPinNode(ids)`, then `setNodePositions(getNodePositions(), true)` to wake the settled layout. This also releases nodes pinned through the `pinned` flag of `setNodePositions` (the drag handler's way); the flag does not stick after `unPinNode`, and passing `getNodePositions()` back did not re-pin the node in a runtime check. `getNodePositions()` can still report `pinned: true` for such a node, because it echoes the earlier `setNodePositions` input, so do not read the pin state from it. *runtime*
- Fixed anchors under `forceDirected`: insert the anchors with `pinned: true`, then `setNodePositions(anchors, true)` right after construction so the layout continues around them. Releasing them: `unPinNode(ids)` then `setNodePositions(getNodePositions(), true)`. *runtime*

## Node visual states

Boolean node properties that change how a node is drawn. Set them through node data (`addAndUpdateElementsInGraph`, `updateElementsInGraph`, the React `nodes` prop); the interaction handlers set `selected` and `hovered` for you.

| Property | Set by | What it draws |
|---|---|---|
| `selected` | `ClickInteraction` with `selectOnClick`, box / lasso select, or you | The selected ring (`styling.selectedBorderColor` and `selectedInnerBorderColor`) plus a drop shadow (`styling.dropShadowColor`) |
| `hovered` | `HoverInteraction` with `drawShadowOnHover`, or you | The drop shadow only, without the ring. Ignored while the node is `disabled` |
| `activated` | You only; no handler sets it | A pulsing ring that expands from the node and fades out, in the node's colour. Both renderers. Not drawn while `disabled`. Use it to flag a node, for example a search hit or the current step of a path |
| `disabled` | You | The node and its caption are drawn in `styling.disabledItemColor` / `disabledItemFontColor` and get no shadow, hover or pulse |
| `pinned` | You, `pinNode`, `DragNodeInteraction` | Nothing: it only holds the node in place in the force-directed layout (see above) |

*source*

## Coordinates

`getNodes()` returns `x` / `y` in layout space and `clientPosition` relative to the canvas element. `getNodePositions()` returns layout coordinates only. *types*

Layout → screen: `screen = (world - pan) * scale + containerSize / 2`, with `scale = getScale()` and `pan = getPan()`. A node's `size` is its radius in world units. *runtime*

## Layout never settles

- Pin anchor nodes (`pinNode`).
- Use `hierarchical` for tree-shaped data.
- Reduce the node count.
- There is no `layoutTimeLimit` option; older guidance that mentions it is wrong. *types*
