"""Disposable emulator add-on body. Never included in the installable package."""
import _frozen_importlib
import _imp
import threading
import time
import xbmc

start = threading.Event()
held = threading.Event()


def event(name):
    xbmc.log('INFINITY_STARTUP_OVERLAP_' + name + ' ' + str(threading.get_native_id()) +
             ' ' + str(time.monotonic_ns()), xbmc.LOGINFO)


def holder():
    if not start.wait(4):
        return
    _imp.acquire_lock()
    try:
        held.set()
        # Exceed Kodi's five-second regular script-stop grace period.
        time.sleep(8)
    finally:
        _imp.release_lock()
        event('RELEASED')


def waiter():
    if not held.wait(6):
        return
    event('WAITING')
    try:
        with _frozen_importlib._ImportLockContext():
            event('ENTERED')
    except SystemExit:
        event('CANCELLED')
        raise


threading.Thread(target=holder).start()
threading.Thread(target=waiter).start()
event('REQUESTED')
xbmc.executebuiltin('StopScript(script.infinityqastartup.overlap)', False)
start.set()
