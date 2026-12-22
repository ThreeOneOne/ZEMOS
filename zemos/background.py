"""Run filesystem work in the background and deliver only the current result to GTK."""

from concurrent.futures import ThreadPoolExecutor

from gi.repository import GLib


class BackgroundTasks:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="zemos")
        self.pending = {}
        self.closed = False

    def cancel(self, channel):
        previous = self.pending.pop(channel, None)
        if previous is not None:
            previous.cancel()

    def submit(self, channel, function, args, callback):
        if self.closed:
            return
        self.cancel(channel)
        future = self.pool.submit(function, *args)
        self.pending[channel] = future

        def finish(task):
            # The worker may finish after the user has selected another file.
            if self.pending.get(channel) is not task:
                return GLib.SOURCE_REMOVE
            del self.pending[channel]
            try:
                result = task.result()
            except Exception as error:
                callback(None, error)
            else:
                callback(result, None)
            return GLib.SOURCE_REMOVE

        future.add_done_callback(lambda task: GLib.idle_add(finish, task))

    def shutdown(self):
        self.closed = True
        self.pending.clear()
        self.pool.shutdown(wait=False, cancel_futures=True)
