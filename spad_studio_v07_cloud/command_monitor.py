"""Subprocess monitoring without Streamlit calls from worker threads."""
import subprocess, time, threading, queue, os, signal
from collections import deque


def run_command(cmd, cwd=None, env=None, timeout=600, progress=None, log_sink=None):
    cmd = [str(x) for x in cmd]
    started = time.monotonic()
    lines = deque(maxlen=200)
    q = queue.Queue()
    if log_sink: log_sink("COMMAND: " + repr(cmd))
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors='replace', bufsize=1, start_new_session=(os.name == "posix"))
    def reader():
        try:
            for line in p.stdout:
                q.put(line.rstrip())
        finally:
            q.put(None)
    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    ended = False
    try:
        while not ended or p.poll() is None:
            if time.monotonic()-started > timeout:
                raise TimeoutError(f'Command exceeded {timeout}s: {cmd}\n'+'\n'.join(lines))
            try:
                line = q.get(timeout=0.5)
                if line is None: ended = True
                else:
                    lines.append(line)
                    if log_sink: log_sink(line)
            except queue.Empty:
                pass
            if progress: progress('\n'.join(lines))
        if p.returncode:
            raise RuntimeError(f'Command failed ({p.returncode}): {cmd}\n'+'\n'.join(lines))
        return '\n'.join(lines)
    finally:
        if p.poll() is None:
            if os.name == "posix":
                try: os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError: pass
            else: p.kill()
            p.wait()
        p.stdout.close()
