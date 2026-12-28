# React wrappers

When you need this: you use `<InteractiveNvlWrapper>` or `<BasicNvlWrapper>` from `@neo4j-nvl/react` and something does not react to a prop change, a callback sees stale state, or an interaction does not start.

Verification tags: **source** = `packages/react/src` in the NVL repository, **types** = shipped `.d.ts`, **runtime** = observed in a running app.

## Which wrapper

- `<InteractiveNvlWrapper>`: `<BasicNvlWrapper>` plus every interaction handler, toggled through `mouseEventCallbacks` and `keyboardEventCallbacks`.
- `<BasicNvlWrapper>`: NVL only. Use it when you wire interactions yourself through the `ref`.

Both forward a `ref` to the `NVL` instance (`useRef<NVL>(null)`) and pass unknown props to the container `<div>`. The container is `height: 100%`, so the **parent** needs an explicit height. *source*

## Ref methods before NVL exists

The `ref` exposes every NVL method, but each call returns `null` while no NVL instance exists: before the first effect has run, and while creation is deferred because `nvlOptions.minimapContainer` is `null`. Chaining on the result, such as `ref.current.getNodes().map(...)`, then throws `Cannot read properties of null (reading 'map')`. Use `ref.current?.getNodes()?.map(...)` and do instance work from `nvlCallbacks.onInitialization` or `onLayoutDone`. *source, runtime*

## `mouseEventCallbacks` → handler

A key set to a function enables its handler and registers the callback; `true` enables the handler without registering a new callback. `false` destroys the handler and all callbacks registered on it. Several keys can share one handler, so `false` on one key can disable the other keys too; enabled keys evaluated later can recreate it. To keep a shared handler off, set all of its keys to `false`.

On the first render, omitted keys are off. On later renders, omitted keys leave the previous callback and handler registration unchanged, so an object containing only the callbacks to update does not disable the others. Use `false` to disable a key explicitly. *source*

| Handler | Keys |
|---|---|
| Hover | `onHover` |
| Click | `onNodeClick`, `onRelationshipClick`, `onCanvasClick`, `onClusterClick`, and the `...DoubleClick` / `...RightClick` variants |
| Pan | `onPan` |
| Zoom (wheel) | `onZoomAndPan` |
| Drag nodes | `onDrag`, `onDragStart`, `onDragEnd` |
| Draw | `onHoverNodeMargin`, `onDrawStarted`, `onDrawEnded` |
| Box select | `onBoxStarted`, `onBoxSelect` |
| Lasso | `onLassoStarted`, `onLassoSelect` |
| Keyboard (`keyboardEventCallbacks`) | `onKeyDown`, `onKeyUp`, `onNodeFocus`, `onNodeBlur` |

There is no `onZoom` key. `{ onZoom: true }` is ignored and wheel zoom stays off. *source*

Dragging pins: the drag handler sets `pinned: true` on every node it moves and nothing releases it, so dragged nodes stay put when the layout runs again. To let them rejoin the layout, un-pin in `onDragEnd`: *source*

```tsx
onDragEnd: (nodes) => {
  nvlRef.current?.unPinNode(nodes.map((n) => n.id))
  nvlRef.current?.setNodePositions(nvlRef.current.getNodePositions(), true)
}
```

## `nvlCallbacks` are captured once

`BasicNvlWrapper` registers the `nvlCallbacks` functions when it creates NVL. Replacing the object or adding, removing, or replacing a callback on later renders does not update the registration. A callback that closes over React state therefore sees the state from the render that created NVL. *source*

Keep the callback stable and read changing values through a ref. Memoising a callback that still closes over render state is not enough:

```tsx
const selectedRef = useRef(selected)
selectedRef.current = selected

const nvlCallbacks = useMemo(() => ({
  onLayoutDone: () => console.log('layout done, selected:', selectedRef.current)
}), [])
```

## Which `nvlOptions` update after creation

Only these are watched by effects: `layout` (`setLayout`), `layoutOptions` (deep-compared, `setLayoutOptions`), `renderer` (`setRenderer`), `disableWebGL` (`setDisableWebGL`). Everything else (`styling`, `minZoom`, `initialZoom`, `disableTelemetry`, `disableWebWorkers`, ...) is read at construction. *source*

Separate props with live effects: `positions` (`setNodePositions`), `zoom` and `pan` (`setZoom` / `setPan` / `setZoomAndPan`). *source*

To change a creation-time option, call `nvlRef.current.restart(newOptions, true)` or remount the wrapper with a `key`.

## `nodes` / `rels` diffing

On every render the wrapper diffs the new arrays against the previous ones by `id`, then calls `addAndUpdateElementsInGraph` for added and changed elements and `removeNodesWithIds` / `removeRelationshipsWithIds` for removed ones. *source*

- Only keys whose value changed are sent, so updates are partial. A key set to `undefined` is sent; a key that is omitted is not. To un-pin, send `pinned: false`: the force-directed layout ignores `pinned: undefined`. *source*
- Never set `x` / `y` on `nodes`; they do not position anything. Use the `positions` prop (calls `setNodePositions` without `updateLayout`) or `setNodePositions` via the ref (see [layouts-and-positions](layouts-and-positions.md)). *source*
- `pinned` does apply through the diff. *runtime*
- Keep the arrays referentially stable between renders (`useMemo`) or the diff runs on every render.

## `minimapContainer` must exist first

`null` and `undefined` are not interchangeable:

- `null` defers NVL creation until an `HTMLElement` is supplied.
- `undefined` or an omitted property creates NVL immediately without a minimap. Supplying an element later does not add one, and replacing the element after creation does not move the minimap.

Do not use `minimapEl ?? undefined` or conditionally spread the property while waiting for the element. Keep the value `null` and hold the element in state via a callback ref. Updating a plain `useRef` does not trigger a render, so NVL can remain deferred indefinitely. The minimap container also needs an explicit width and height. *source*

```tsx
const [minimapEl, setMinimapEl] = useState<HTMLDivElement | null>(null)
const nvlOptions = useMemo(() => ({ minimapContainer: minimapEl }), [minimapEl])

<div ref={setMinimapEl} style={{ width: 200, height: 150 }} />
<InteractiveNvlWrapper nvlOptions={nvlOptions} ... />
```

## `interactionOptions` replaces the defaults

The default is `{ selectOnClick: false, drawShadowOnHover: true, selectOnRelease: false, excludeNodeMargin: true }`. Passing the prop replaces this object, so `interactionOptions={{ selectOnClick: true }}` turns the hover shadow off. Pass every option you want. *source*

Keep the object stable (`useMemo`); a new object each render re-runs every interaction effect.

## Selection toggles twice / handlers duplicated

Flipping `selectOnClick` or other `interactionOptions` across renders, or registering your own `container.addEventListener('click')` next to the wrapper's `ClickInteraction`, produces double handling. Set the options once and use the wrapper's callbacks.

## `<StaticPictureWrapper>` size and CSS

The `<img>` carries the `width` / `height` props both as attributes and as inline styles (`style="display: block; width: 500px; height: 500px; object-fit: contain"`; defaults `500` × `500`). An inline style beats a stylesheet rule, so scaling it with CSS (`width: 100%`, `height: auto`) has no effect unless the rule uses `!important`. Alternatively, change the `width` / `height` props. `max-width` is not set inline and works without `!important`. *source*

## Many `<StaticPictureWrapper>`s at once

Each instance holds two WebGL contexts until its image is captured, and browsers allow only about 16 per page. Around eight pictures rendering at the same time hit that limit ("Too many active WebGL contexts"). For galleries or lists, pass `nvlOptions={{ disableWebGL: true }}`, or mount the pictures in batches. *source, runtime*

## Teardown

The wrappers call `nvl.destroy()` on unmount and destroy their handlers. Only manual `new NVL(...)` in a `useEffect` needs an explicit `return () => nvl.destroy()`.
