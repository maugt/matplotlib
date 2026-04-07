# Spec: Fix `ax.clear()` un-hiding shared-axis tick labels and adding extra ticks

## Background

`ax.clear()` (via `_AxesBase.cla()`) resets axes state. For shared-axes subplots,
matplotlib hides inner tick labels by storing `label1On=False` / `label2On=False` in
`axis._major_tick_kw` and `axis._minor_tick_kw`. When `cla()` calls `axis.clear()`,
those dictionaries are wiped (`_reset_major_tick_kw` + `_reset_minor_tick_kw`). The
subsequent `sharex(other)` / `sharey(other)` call restores locators, formatters, and
limits — but **not** tick keyword parameters. New ticks are then created from the blank
`_major_tick_kw`, causing previously-hidden labels to reappear and extra ticks to show.

The same mechanism also causes minor-tick visibility to misbehave (extra ticks on
top/right sides visible when not expected).

## Files to modify

- `lib/matplotlib/axes/_base.py` — in `_AxesBase.cla()` (lines 1182-1312): stash
  `_major_tick_kw` and `_minor_tick_kw` for x/y axes before clearing; restore them
  after re-establishing sharing, so label-visibility settings survive the clear.

## Context files

- `lib/matplotlib/axis.py` — `Axis.clear()` (line 788), `_reset_major_tick_kw()` (line
  776), `_reset_minor_tick_kw()` (line 782), `reset_ticks()` (line 823): understand
  exactly what gets wiped and in what order.
- `lib/matplotlib/axes/_subplots.py` — `SubplotBase._label_outer_xaxis()` (line 115)
  and `_label_outer_yaxis()` (line 131): understand which keys are written into
  `_major_tick_kw` / `_minor_tick_kw` to hide labels.
- `lib/matplotlib/tests/test_axes.py` — `test_twinx_cla()` (line 288): existing
  pattern for asserting axis/patch visibility survives `cla()`.
- `lib/matplotlib/tests/test_subplots.py` — `test_subplots_hide_ticklabels()` (line
  162): existing test that reads `_major_tick_kw["label1On"]` / `["label2On"]` to
  verify inner-subplot label hiding.

## Acceptance criteria

- [ ] After calling `ax.clear()` on any subplot in a `sharex=True, sharey=True` grid,
  inner subplots must have `xaxis._major_tick_kw["label1On"] == False` (bottom labels
  hidden) and `yaxis._major_tick_kw["label2On"] == False` (right labels hidden), same
  as immediately after `subplots()` creation.
- [ ] After `ax.clear()` followed by `ax.plot(...)`, tick labels on inner subplot edges
  must not be visible.
- [ ] `test_twinx_cla` continues to pass (axis/patch visibility preserved for twin axes).
- [ ] `test_subplots_hide_ticklabels` continues to pass.
- [ ] No new ticks appear on non-default sides (top/right) after `clear()` on a subplot.

## Build/test

```bash
cd /home/agent/workspace
python -m pytest lib/matplotlib/tests/test_subplots.py lib/matplotlib/tests/test_axes.py::test_twinx_cla -x -v
```

## Tests

Add a new test in `lib/matplotlib/tests/test_subplots.py`:

```
def test_shared_axes_clear_preserves_tick_visibility():
    """ax.clear() must not un-hide inner shared-axis tick labels."""
    fig, axs = plt.subplots(2, 2, sharex=True, sharey=True)

    def assert_inner_labels_hidden(axs):
        # Helper: verify postcondition — same state as right after subplots()
        a1, a2, a3, a4 = axs.flatten()
        # top-row inner axes: bottom x labels hidden
        assert a1.xaxis._major_tick_kw.get("label1On", True) == False  # bottom hidden
        assert a2.xaxis._major_tick_kw.get("label1On", True) == False  # bottom hidden
        # right-column inner axes: left y labels hidden
        assert a2.yaxis._major_tick_kw.get("label1On", True) == False  # left hidden
        assert a4.yaxis._major_tick_kw.get("label1On", True) == False  # left hidden

    # State is correct immediately after subplots()
    assert_inner_labels_hidden(axs)

    # After clear() + re-plot, state must be identical
    x = np.arange(0, 2 * np.pi, 0.01)
    for ax in axs.flatten():
        ax.clear()
        ax.plot(x, np.sin(x))

    assert_inner_labels_hidden(axs)
```

Use the `assert_inner_labels_hidden` helper — do **not** hand-check expected values;
the helper encodes the invariant `state_after_clear == state_after_construction`.

Also add a parametric variant that exercises `sharex='col'` and `sharey='row'` to
catch partial-sharing configurations.

## Invariants

**BehaviorPreservation(`cla_before`, `cla_after`)**: For each `_major_tick_kw` /
`_minor_tick_kw` key set by `label_outer()` / `_label_outer_xaxis()` /
`_label_outer_yaxis()`, the value after `cla()` must equal the value before `cla()` for
shared axes.

**StateConsistency(shared-axis stash/restore)**: If `_sharex is not None`, the stash of
`xaxis._major_tick_kw` must happen *before* `xaxis.clear()` and the restore must happen
*after* `sharex(self._sharex)` completes. Stash/restore must be symmetric — every key
stashed must be restored, no partial updates.

## Patterns

**Stash-and-restore for shared axis tick params** — follow the existing pattern in
`_AxesBase.cla()` at lines 1186-1193 where `xaxis_visible` and `yaxis_visible` are
stashed before `axis.clear()` and restored afterwards (lines 1305-1310). Apply the
identical pattern to `_major_tick_kw` and `_minor_tick_kw`:

```python
# === BEFORE axis.clear() calls (after line 1193) ===
if self._sharex is not None:
    x_major_tick_kw = dict(self.xaxis._major_tick_kw)
    x_minor_tick_kw = dict(self.xaxis._minor_tick_kw)
if self._sharey is not None:
    y_major_tick_kw = dict(self.yaxis._major_tick_kw)
    y_minor_tick_kw = dict(self.yaxis._minor_tick_kw)

# === AFTER sharex()/sharey() calls AND after visibility restore (after line 1310) ===
if self._sharex is not None:
    self.xaxis._major_tick_kw.update(x_major_tick_kw)
    self.xaxis._minor_tick_kw.update(x_minor_tick_kw)
if self._sharey is not None:
    self.yaxis._major_tick_kw.update(y_major_tick_kw)
    self.yaxis._minor_tick_kw.update(y_minor_tick_kw)
```

Use `dict(...)` for shallow copy (values are primitives: bool/int). Do NOT deep-copy.

## Enumerations

**Exit paths in `_AxesBase.cla()`**: The method has one normal exit path (line 1312,
`self.stale = True`). No early returns. Stash must happen before both `xaxis.clear()`
and `yaxis.clear()`; restore must happen after both `sharex()` and `sharey()` blocks.

**Keys in `_major_tick_kw` set by `_label_outer_xaxis` / `_label_outer_yaxis`**:
- `label1On` (from `labelbottom` / `labelleft`)
- `label2On` (from `labeltop` / `labelright`)

These are the only keys that must survive. The stash/restore using `dict.update()` will
carry all keys including `gridOn`, which is safe — `_reset_major_tick_kw` sets `gridOn`
from rcParams, and the update will overwrite it with the stashed value. Verify this does
not regress `test_subplots_hide_ticklabels`.

**Callers of `_AxesBase.cla()`** (must not regress):
- `Axes.__init__()` — calls `cla()` during init before `_sharex`/`_sharey` are set, so
  the `is not None` guards prevent stash/restore during init.
- `test_twinx_cla` — twin axes set `xaxis_visible=False`; the existing visibility
  restore at lines 1305-1310 must still run *after* the new tick-param restore.
- User code calling `ax.clear()` directly — covered by the new test.

## DO NOT change

- `lib/matplotlib/axis.py` — do not modify `Axis.clear()`, `_reset_major_tick_kw()`,
  or `reset_ticks()`; the fix is entirely in `_AxesBase.cla()`.
- `lib/matplotlib/axes/_subplots.py` — `label_outer()` and its helpers are correct;
  do not alter them.
- The order of operations in `cla()` after line 1312 — `self.stale = True` must remain
  the last statement.
- `test_twinx_cla` assertions — must pass unchanged.

## Configuration

No configuration values involved. All behavior is determined by existing rcParams
already read in `_reset_major_tick_kw()` (e.g. `axes.grid`). Do not hardcode any
rcParam values in the fix.
