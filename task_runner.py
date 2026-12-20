"""Run batch tasks on a background thread with progress and cancellation.

Uses Anki's ``CollectionOp`` when available so database work never blocks the
UI; older versions fall back to ``mw.taskman.with_progress``.  The task
function is called with ``col=...`` and ``progress=callback`` keyword
arguments.  ``progress(done, total, item)`` returns ``False`` after the user
cancels via Esc/Close on the progress dialog; the task then stops early and
keeps the changes already made as a single undo step.

``on_done`` and ``on_error`` are always invoked on the main thread.
"""

from __future__ import annotations

import inspect
import threading
import time
from typing import Any, Callable, Optional

from .anki_compat import empty_changes
from .logic import BatchResult

TaskFunc = Callable[..., BatchResult]

PROGRESS_INTERVAL = 0.15


class TaskRunner:
    def __init__(
        self,
        parent: Any,
        label: str,
        func: TaskFunc,
        kwargs: dict,
    ) -> None:
        self.parent = parent
        self.label = label
        self.func = func
        self.kwargs = dict(kwargs)
        self._cancel = threading.Event()
        self._timer: Any = None
        self._last_progress = 0.0

    @property
    def cancel_event(self) -> threading.Event:
        return self._cancel

    # -- cancellation polling on the main thread ---------------------------
    def _poll_cancel(self) -> None:
        from aqt import mw

        try:
            if mw.progress.want_cancel():
                self._cancel.set()
                self._stop_timer()
        except Exception:
            pass

    def _start_timer(self) -> None:
        from aqt import mw

        try:
            try:
                from PyQt6.QtCore import QTimer  # type: ignore
            except ImportError:
                from PyQt5.QtCore import QTimer  # type: ignore

            timer = QTimer(mw)
            timer.setSingleShot(False)
            timer.setInterval(150)
            timer.timeout.connect(self._poll_cancel)
            timer.start()
            self._timer = timer
        except Exception:
            self._timer = None

    def _stop_timer(self) -> None:
        timer = self._timer
        self._timer = None
        if timer is not None:
            try:
                timer.stop()
                timer.deleteLater()
            except Exception:
                pass

    # -- progress callback executed on the worker thread --------------------
    def _progress(self, done: int, total: int, item: str = "") -> bool:
        from aqt import mw

        if self._cancel.is_set():
            return False

        now = time.monotonic()
        if self._last_progress and now - self._last_progress < PROGRESS_INTERVAL:
            return True
        self._last_progress = now

        text = f"{self.label}: {done}/{total}"
        if item:
            text += f" - {item}"
        total = max(int(total), 0)
        done = min(int(done), total) if total else int(done)

        def update() -> None:
            try:
                mw.progress.update(label=text, value=done, max=max(total, 1))
            except Exception:
                pass

        try:
            mw.taskman.run_on_main(update)
        except Exception:
            pass
        return True

    # -- task body executed on the worker thread ----------------------------
    def _run_op(self, col: Any) -> BatchResult:
        kwargs = dict(self.kwargs)
        kwargs["col"] = col
        kwargs["progress"] = self._progress
        try:
            params = inspect.signature(self.func).parameters
        except (TypeError, ValueError):
            params = {}
        if "cancel_check" in params:
            kwargs["cancel_check"] = self._cancel.is_set
        result = self.func(**kwargs)
        if result.changes is None:
            try:
                result.changes = empty_changes(col)
            except Exception:
                pass
        return result

    def start(
        self,
        on_done: Callable[[BatchResult], None],
        on_error: Callable[[Exception], None],
    ) -> None:
        from aqt import mw

        self._start_timer()

        def wrapped_done(result: BatchResult) -> None:
            self._stop_timer()
            on_done(result)

        def wrapped_failure(exc: Exception) -> None:
            self._stop_timer()
            on_error(exc)

        def finish_legacy(future: Any) -> None:
            try:
                result = future.result()
            except Exception as exc:
                wrapped_failure(exc)
                return
            wrapped_done(result)

        try:
            from aqt.operations import CollectionOp  # type: ignore
        except ImportError:
            CollectionOp = None  # type: ignore

        if CollectionOp is not None:
            try:
                (
                    CollectionOp(mw, self._run_op)
                    .success(wrapped_done)
                    .failure(wrapped_failure)
                    .run_in_background()
                )
            except Exception as exc:
                self._stop_timer()
                try:
                    mw.taskman.run_on_main(lambda: wrapped_failure(exc))
                except Exception:
                    wrapped_failure(exc)
            return

        try:
            mw.taskman.with_progress(
                self._legacy_task,
                finish_legacy,
                parent=self.parent,
                label=self.label,
            )
        except Exception as exc:
            self._stop_timer()
            try:
                mw.taskman.run_on_main(lambda: wrapped_failure(exc))
            except Exception:
                wrapped_failure(exc)

    def _legacy_task(self) -> BatchResult:
        from aqt import mw

        return self._run_op(mw.col)


def run_batch_task(
    parent: Any,
    label: str,
    func: TaskFunc,
    kwargs: dict,
    *,
    on_done: Callable[[BatchResult], None],
    on_error: Callable[[Exception], None],
    on_created: Optional[Callable[["TaskRunner"], None]] = None,
) -> TaskRunner:
    """Start a background task; returns the runner (keep a reference).

    ``on_created`` runs after the runner is constructed but before the task
    starts, so callers can store the reference (for example to block closing
    the dialog) even when the task fails synchronously.
    """
    runner = TaskRunner(parent, label, func, kwargs)
    if on_created is not None:
        on_created(runner)
    runner.start(on_done, on_error)
    return runner
