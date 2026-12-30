"""An event loop that skips the waiting.

Whenever nothing is left to do right now, the clock jumps to the next timer. So
Home Assistant runs through a whole evening in moments, and every timer, delay
and template that uses now() still fires at its own time and in the right order.
"""

import asyncio
import selectors

import time_machine


class SkippingSelector(selectors.DefaultSelector):
    """The loop calls select() to wait until its next timer is due."""

    loop = None

    def select(self, timeout=None):
        if timeout is None or timeout <= 0 or self.loop.threads_busy:
            # Work takes a moment too. If the clock stood still, a timer that is
            # rescheduled because it fired a microsecond early would fire forever.
            self.loop.skip(0.00001)
            # Threads need real time. They wake the loop up when they're done.
            return super().select(timeout)
        self.loop.skip(timeout)
        return super().select(0)


class VirtualTimeLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        self._now = 0.0
        self._epoch = 0.0
        self._clock = None
        self.threads_busy = 0
        selector = SkippingSelector()
        selector.loop = self
        super().__init__(selector)

    def time(self):
        return self._now

    def skip(self, seconds):
        self._now += seconds
        if self._clock:
            self._clock.move_to(self._epoch + self._now)

    def set_clock(self, clock: time_machine.Traveller, when):
        """Let the wall clock start at this time and follow the loop."""
        self._clock = clock
        self._epoch = when.timestamp() - self._now
        self.skip(0)

    def stop_clock(self):
        """Leave the wall clock alone from now on."""
        self._clock = None

    def run_in_executor(self, executor, func, *args):
        future = super().run_in_executor(executor, func, *args)
        self.threads_busy += 1
        future.add_done_callback(self._thread_done)
        return future

    def _thread_done(self, _future):
        self.threads_busy -= 1

    async def shutdown_default_executor(self, timeout=None):
        self.threads_busy += 1
        try:
            await super().shutdown_default_executor(timeout)
        finally:
            self.threads_busy -= 1
