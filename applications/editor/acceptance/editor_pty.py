#!/usr/bin/env python3
# THE LICENSED WORK IS PROVIDED UNDER THE TERMS OF THE ADAPTIVE PUBLIC LICENSE
# ("LICENSE") AS FIRST COMPLETED BY: Guillermo Adrián Molina. ANY USE, PUBLIC
# DISPLAY, PUBLIC PERFORMANCE, REPRODUCTION OR DISTRIBUTION OF, OR PREPARATION
# OF DERIVATIVE WORKS BASED ON, THE LICENSED WORK CONSTITUTES RECIPIENT'S
# ACCEPTANCE OF THIS LICENSE AND ITS TERMS, WHETHER OR NOT SUCH RECIPIENT
# READS THE TERMS OF THE LICENSE. "LICENSED WORK" AND "RECIPIENT" ARE DEFINED
# IN THE LICENSE. A COPY OF THE LICENSE IS LOCATED IN THE TEXT FILE ENTITLED
# "LICENSE.TXT" ACCOMPANYING THE CONTENTS OF THIS FILE. IF A COPY OF THE
# LICENSE DOES NOT ACCOMPANY THIS FILE, A COPY OF THE LICENSE MAY ALSO BE
# OBTAINED AT THE FOLLOWING WEB SITE:
# https://github.com/guillermomolina/protos-tools
#
# Software distributed under the License is distributed on an "AS IS" basis,
# WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for
# the specific language governing rights and limitations under the License.
"""Real-PTY acceptance harness for the ProtosEdit package.

External test infrastructure only: the Editor never depends on Python.
It runs in the uv environment described in acceptance/README.md
(requirements.txt); the harness itself downloads or installs nothing.

The harness runs an explicitly supplied ``protos`` Native launcher
with ``protos ... run Main ...`` from a private copy of the package, under a
results directory inside this repository. Each interactive scenario starts
the launcher in a new session whose controlling terminal is a fresh
pseudoterminal of known geometry. A minimal Python bootstrap acquires the
inherited slave as controlling terminal with ``TIOCSCTTY`` and replaces
itself with the launcher through ``os.execvp``. Standard streams are
separate pipes; they never stand in for the terminal.

The child always runs with an explicit terminal type (``--term``, default
``xterm-256color``) and a UTF-8 locale, never the harness's accidental
TERM. Key sequences are taken from that type's terminfo entry through the
standard ``curses`` module; if the entry is unavailable every interactive
scenario is reported NOT RUN.

Evidence is kept distinct:

* Visible state: a persistent libvterm screen, with explicit predicate transitions.
* Raw PTY bytes: independent, incremental diagnostic and lifecycle evidence.
* Effects: file contents checked from the host after the process ended.
* Process result: exit status.
* Terminal restoration: termios attributes before and after.

Timeouts only detect hangs. Short pauses after Escape are transport (so the
terminal library sees a lone Escape), never proof that an action finished.
Every scenario runs; failures accumulate; a scenario that cannot run is
reported NOT RUN, never PASS. Logs are kept for every outcome, including
timeouts and forced termination.

Cancellation races before and after publication commit are covered by the
deterministic consumer tests in tests/PersistenceTest.protos; this harness
cannot inject a provider race and does not claim to.
"""

import argparse
import curses
import errno
import fcntl
import json
import os
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import sys
import termios
import time

from terminal_observation import TerminalObservation, LIBRARY_IDENTIFIER, LIBRARY_PROBLEM

PASS = "PASS"
FAIL = "FAIL"
NOT_RUN = "NOT RUN"
SKIPPED = "SKIPPED"

PACKAGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOSITORY = os.path.dirname(os.path.dirname(PACKAGE))
LIMIT = 1048576

BOOTSTRAP = (
    "import fcntl, os, sys, termios\n"
    "fd = int(sys.argv[1])\n"
    "fcntl.ioctl(fd, termios.TIOCSCTTY, 0)\n"
    "os.close(fd)\n"
    "os.execvp(sys.argv[2], sys.argv[2:])\n"
)

MENU = ["new", "open", "save", "saveAs", "reload", "find", "findNext",
        "replace", "gotoLine", "mark", "copy", "cut", "paste", "undo",
        "redo", "systemCopy", "systemPaste", "quit"]
LABELS = ["New", "Open...", "Save", "Save As...", "Reload", "Find...",
          "Find next", "Replace...", "Go to line...", "Set mark / Clear mark",
          "Copy", "Cut", "Paste", "Undo", "Redo", "System Copy", "System Paste", "Quit"]
MENU_HEADING = r"^Commands  Up/Down, Enter runs, Esc closes(?:  \(\d+/\d+\))?\s*$"
PROMPT = "Save as  (Enter confirms, Esc cancels)"


def menu_region(rows):
    # Decorations occupy the first and last two rows. No layout arithmetic
    # for pagination: discover each page from the application's heading.
    for index, row in enumerate(rows[1:-2], 1):
        if re.fullmatch(MENU_HEADING, row):
            return rows[index + 1:-2]
    return ()


def selected_entry(rows, label, available=None):
    labels = ("Set mark", "Clear mark") if label == LABELS[9] else (label,)
    for row in menu_region(rows):
        for value in labels:
            for prefix, enabled, suffix in (("> ", True, ""), (">-", False, "  (unavailable)")):
                if row.rstrip() == prefix + value + suffix and (available is None or available == enabled):
                    return True
    return False


def confirmation_region(rows):
    for index, row in enumerate(rows[1:-2], 1):
        if re.fullmatch(r"[^\w]*(?:Unsaved changes|File changed on disk)[^\w]*", row):
            region = rows[index:-2]
            if any(("Cancel" in line and "Discard" in line) or
                   ("Cancel" in line and "Reload" in line and "Save As" in line)
                   for line in region[1:]):
                return region
    return ()


def editing(rows):
    return (len(rows) >= 6 and rows[-1].startswith("Esc Commands | ")
            and not menu_region(rows) and not confirmation_region(rows)
            and not any("(Enter confirms, Esc cancels)" in row for row in rows[1:-2]))


def saved_state(rows, name, *, header="ProtosEdit"):
    return (editing(rows) and rows[-2].strip() == "Saved " + name
            and re.fullmatch(r"Esc Commands \| Saved \| (?:Mark off|MARK ON)\s*", rows[-1]) is not None
            and rows[0].strip() == header + "  " + name
            and "[Modified]" not in rows[0])


def selected(name, selectors):
    return not selectors or any(part in name for part in selectors)


def successful_results(results):
    active = [status for _, status, _ in results if status != SKIPPED]
    return bool(active) and all(status == PASS for status in active)

ESCAPE_PAUSE = 0.6


class Failure(Exception):
    """A scenario expectation that did not hold."""


class NotRun(Exception):
    """A scenario whose condition could not be exercised here."""


class Keys:
    """Key sequences of one terminal type, from its terminfo entry."""

    CAPABILITIES = {"up": "kcuu1", "down": "kcud1", "right": "kcuf1", "left": "kcub1",
                    "home": "khome", "end": "kend", "backspace": "kbs",
                    "delete": "kdch1", "pageUp": "kpp", "pageDown": "knp"}

    def __init__(self, term):
        self.term = term
        self.problem = None
        self.map = {"escape": b"\x1b", "enter": b"\r", "tab": b"\t"}
        master, slave = pty.openpty()
        try:
            curses.setupterm(term, slave)
            self.smcup = curses.tigetstr("smcup")
            self.rmcup = curses.tigetstr("rmcup")
            for name, capability in self.CAPABILITIES.items():
                value = curses.tigetstr(capability)
                if not value:
                    self.problem = "terminfo %s lacks %s" % (term, capability)
                    return
                self.map[name] = value
        except curses.error as error:
            self.problem = "terminfo entry %r unavailable: %s" % (term, error)
        finally:
            os.close(master)
            os.close(slave)

    def __getitem__(self, name):
        return self.map[name]


class Harness:
    def __init__(self, options):
        self.options = options
        self.results = []
        self.keys = Keys(options.term)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        self.root = os.path.join(options.results, "editor-pty-native-" + stamp)
        os.makedirs(self.root)
        self.package = os.path.join(self.root, "package")
        shutil.copytree(PACKAGE, self.package, ignore=shutil.ignore_patterns("acceptance", "__pycache__"))
        self.environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": os.environ.get("HOME", self.root),
            "TERM": options.term,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
        }

    # ---- launcher ---------------------------------------------------------

    def host(self, libraries=True, fs=None, fs_mode="reinforced", assure=True,
             entropy=True, interrupt=True):
        """Host options that precede Main."""
        argv = [self.options.protos, "run"]
        if interrupt:
            argv.append("--cooperative-interrupt")
        if libraries:
            argv += ["--allow-library", "ncursesw=libncursesw.so.6",
                     "--allow-library", "libc=libc.so.6"]
        if fs is not None:
            argv.append("--allow-filesystem=" + fs)
            if fs_mode is not None:
                argv.append("--filesystem-mode=" + fs_mode)
            if assure:
                argv.append("--assure-filesystem-ordinary-access-profile")
            if entropy:
                argv.append("--allow-entropy")
        return argv

    def directory(self, name, files=None):
        """A fresh authorized directory for one scenario, with `files`."""
        path = os.path.join(self.root, "fs", name)
        os.makedirs(path)
        for relative, content in (files or {}).items():
            with open(os.path.join(path, relative), "wb") as handle:
                handle.write(content)
        return path

    # ---- processes --------------------------------------------------------

    def plain(self, name, argv, cwd=None):
        """Runs argv without a terminal; answers (status, stdout, stderr).
        The record is logged whatever happens."""
        record = {"argv": argv, "cwd": cwd or self.package, "status": None,
                  "timeout": False, "killed": False, "reason": None}
        stdout = stderr = b""
        try:
            completed = subprocess.run(argv, cwd=cwd or self.package, env=self.environment,
                                       stdin=subprocess.DEVNULL, capture_output=True,
                                       timeout=self.options.timeout)
            stdout, stderr = completed.stdout, completed.stderr
            record["status"] = completed.returncode
            return completed.returncode, stdout, stderr
        except subprocess.TimeoutExpired as expired:
            stdout, stderr = expired.stdout or b"", expired.stderr or b""
            record.update(timeout=True, killed=True, reason="timed out; killed")
            raise Failure("timed out; killed")
        finally:
            self.log(name, record, stdout, stderr, b"")

    def interactive(self, name, argv, steps, rows=24, columns=80):
        """Runs argv on a new controlling PTY and performs `steps`. Answers a
        record with status, restoration and failure details. Everything
        observed is logged even when a step, the exit wait or the harness
        itself fails."""
        if self.keys.problem:
            raise NotRun(self.keys.problem)
        if LIBRARY_PROBLEM:
            raise NotRun(LIBRARY_PROBLEM)
        base = os.path.join(self.root, "logs", name)
        os.makedirs(base, exist_ok=True)
        record = {"argv": argv, "cwd": self.package, "rows": rows, "columns": columns,
                  "term": self.options.term, "terminal_observer": LIBRARY_IDENTIFIER,
                  "status": None, "error": None,
                  "timeout": False, "killed": False, "restored": None}
        record_path = os.path.join(base, "run.json")
        with open(record_path, "w") as handle:
            json.dump(record, handle, indent=2)
        master = slave = session = None
        process = None
        before = None
        try:
            master, slave = pty.openpty()
            session = PtySession(master, rows, columns, self.options.timeout, self.keys, base)
            before = termios.tcgetattr(slave)
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", BOOTSTRAP, str(slave)] + argv,
                cwd=self.package, env=self.environment, pass_fds=(slave,),
                start_new_session=True, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            session.attach(process)
            try:
                for step in steps:
                    step(session)
            except Exception as failure:
                record["error"] = str(failure)
                session.failure(str(failure))
            try:
                record["status"] = session.finish(bool(record["error"]), "--cooperative-interrupt" in argv)
            except Failure as failure:
                record["error"] = (record["error"] + "; " if record["error"] else "") + str(failure)
            record["pty_path"] = os.path.join(base, "pty.log")
            return record
        except Exception as error:
            detail = "harness error: %r" % (error,)
            record["error"] = (record["error"] + "; " if record["error"] else "") + detail
            if session is not None:
                session.failure(detail)
            raise
        finally:
            try:
                if process is not None and process.poll() is None:
                    try:
                        session.failure(record["error"] or "forced cleanup")
                    finally:
                        session.signal_group(signal.SIGKILL)
                        process.wait()
                        record["restored"] = False
                        session.killed = True
                if session is not None:
                    record["timeout"] = session.timedOut
                    record["killed"] = session.killed
                    record["diagnostic_interrupt"] = session.diagnostic_interrupt
                if process is not None:
                    record["status"] = process.returncode
                    try:
                        after = termios.tcgetattr(slave)
                        record["termios_equal"] = comparable(before) == comparable(after)
                        record["restored"] = not record["killed"] and record["termios_equal"]
                    except termios.error as error:
                        record["restored"] = None
                        record["termiosError"] = str(error)
            finally:
                try:
                    if session is not None:
                        session.close()
                finally:
                    try:
                        if process is not None:
                            record["status"] = process.returncode
                            for stream in (process.stdout, process.stderr):
                                if stream is not None:
                                    stream.close()
                        with open(record_path, "w") as handle:
                            json.dump(record, handle, indent=2)
                    finally:
                        for descriptor in (master, slave):
                            if descriptor is not None:
                                os.close(descriptor)

    def log(self, name, record, stdout, stderr, output):
        base = os.path.join(self.root, "logs", name)
        os.makedirs(base, exist_ok=True)
        with open(os.path.join(base, "run.json"), "w") as handle:
            json.dump(record, handle, indent=2, default=str)
        for suffix, data in (("stdout", stdout), ("stderr", stderr), ("pty", output)):
            with open(os.path.join(base, suffix + ".log"), "wb") as handle:
                handle.write(data or b"")

    # ---- bookkeeping ------------------------------------------------------

    def run(self, name, body):
        try:
            outcome = body()
            if outcome is None:
                outcome = (PASS, "")
        except NotRun as reason:
            outcome = (NOT_RUN, str(reason))
        except Failure as failure:
            outcome = (FAIL, str(failure))
        except Exception as error:  # Harness or environment failure: still reported.
            outcome = (FAIL, "harness error: %r" % (error,))
        self.results.append((name,) + outcome)
        print("%-8s %s %s" % (outcome[0], name, outcome[1]), flush=True)

    def summary(self):
        path = os.path.join(self.root, "summary.txt")
        with open(path, "w") as handle:
            for name, status, detail in self.results:
                handle.write("%s\t%s\t%s\n" % (status, name, detail))
        counts = {status: 0 for status in (PASS, FAIL, NOT_RUN, SKIPPED)}
        for _, status, _ in self.results:
            counts[status] += 1
        detail = "%d passed, %d failed, %d not run, %d skipped" % (
            counts[PASS], counts[FAIL], counts[NOT_RUN], counts[SKIPPED])
        if not any(status != SKIPPED for _, status, _ in self.results):
            detail += "; selector matched no scenarios"
        with open(path, "a") as handle:
            handle.write(detail + "\n")
        print("\n%s; logs in %s" % (detail, self.root))
        return successful_results(self.results)


class PtySession:
    """Drains the PTY master and both pipes through one selector."""

    def __init__(self, master, rows, columns, timeout, keys, base):
        self.master = master
        self.timeout = timeout
        self.keys = keys
        self.observer = TerminalObservation(rows, columns)
        self.base = base
        self.logs = {}
        try:
            for name in ("pty", "stdout", "stderr", "progress"):
                self.logs[name] = open(os.path.join(base, name + ".log"), "ab")
            self.eof = set()
            self.last_screen = None
            self.process = None
            self.phase = self.observer.boundary()
            self.timedOut = False
            self.killed = False
            self.diagnostic_interrupt = False
            self.resize(rows, columns)
            self.snapshot()
        except BaseException:
            self.close()
            raise

    def attach(self, process):
        self.process = process

    def signal_group(self, sig):
        # start_new_session makes this child's PID its own process-group ID.
        if self.process.poll() is None:
            try:
                os.killpg(self.process.pid, sig)
            except ProcessLookupError:
                self.process.wait()

    def resize(self, rows, columns):
        self.observer.resize(rows, columns)
        self.rows, self.columns = rows, columns
        # The kernel signals SIGWINCH to the terminal's foreground group.
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))

    def boundary(self, action):
        self.phase = self.observer.boundary()
        self.progress("action: " + action)

    def progress(self, message):
        self.logs["progress"].write(("%.6f %dx%d received=%d %s\n" % (
            time.monotonic(), self.rows, self.columns, self.observer.received, message)).encode("utf-8"))
        self.logs["progress"].flush()

    def snapshot(self):
        rows = self.observer.snapshot()
        if rows != self.last_screen:
            with open(os.path.join(self.base, "screen.txt"), "w", encoding="utf-8") as handle:
                handle.write("\n".join(rows) + "\n")
            self.last_screen = rows

    def failure(self, message):
        self.progress("failure: " + message)
        path = os.path.join(self.base, "failure-screen.txt")
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(self.observer.snapshot()) + "\n")

    def close(self):
        error = None
        try:
            for handle in self.logs.values():
                try:
                    handle.close()
                except OSError as failure:
                    error = error or failure
        finally:
            self.observer.close()
        if error is not None:
            raise error

    def drain(self, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.pump(deadline - time.monotonic())

    def pump(self, wait):
        streams = [] if self.master in self.eof else [self.master]
        if self.process is not None:
            streams += [s for s in (self.process.stdout, self.process.stderr)
                        if s is not None and not s.closed and s not in self.eof]
        readable, _, _ = select.select(streams, [], [], max(0.0, min(wait, 0.1)))
        for stream in readable:
            if stream == self.master:
                try:
                    data = os.read(self.master, 65536)
                except OSError as error:
                    if error.errno != errno.EIO:
                        raise
                    data = b""
                name = "pty"
            else:
                data = os.read(stream.fileno(), 65536)
                name = "stdout" if stream is self.process.stdout else "stderr"
            if not data:
                self.eof.add(stream)
                if stream != self.master:
                    stream.close()
                continue
            self.logs[name].write(data)
            self.logs[name].flush()
            if name == "pty":
                self.observer.feed(data)
                self.snapshot()

    def wait(self, predicate, description, mode="transition"):
        """Readiness accepts initial state; transitions require this predicate
        to have been false before input; redraw requires actual received bytes."""
        self.progress("expect %s: %s" % (mode, description))
        deadline = time.monotonic() + self.timeout
        while True:
            if self.process.poll() is not None:
                raise Failure("process exited while expecting live session: " + description)
            rows = self.observer.snapshot()
            if mode == "ready":
                matched = predicate(rows)
            elif mode == "redraw":
                matched = self.observer.received > self.phase[0] and predicate(rows)
            else:
                matched = self.observer.transitioned(self.phase, predicate)
            if matched:
                self.progress("completed: " + description)
                return
            if time.monotonic() > deadline:
                self.timedOut = True
                raise Failure("timed out waiting for " + description)
            self.pump(0.1)

    def wait_for(self, pattern):
        if isinstance(pattern, bytes):
            pattern = pattern.decode("utf-8")
        # All generic status expectations use the operation-status row.
        if pattern == "Unsaved changes" or pattern == "File changed on disk":
            predicate = lambda rows: bool(confirmation_region(rows)) and any(
                re.search(pattern, row) for row in confirmation_region(rows)[:1])
        elif pattern == "Esc Commands":
            self.wait(editing, "editor state already synchronized by resize", mode="ready")
            return
        elif pattern == "Save as":
            predicate = lambda rows: any(row.strip() == PROMPT for row in rows[1:-2])
        elif pattern.startswith("Saved "):
            name = pattern[len("Saved "):].replace("\\.", ".")
            predicate = lambda rows: saved_state(rows, name)
        elif pattern == "Cancelled":
            predicate = lambda rows: editing(rows) and rows[-2].strip() == "Cancelled"
        elif pattern == "Saving is unavailable":
            predicate = lambda rows: bool(confirmation_region(rows)) and any(
                pattern in row for row in confirmation_region(rows))
        else:
            predicate = lambda rows: len(rows) >= 6 and re.search(pattern, rows[-2]) is not None
            if pattern in ("Not saved", "Save is unavailable"):
                predicate = lambda rows: (editing(rows) and re.search(pattern, rows[-2]) is not None
                                           and "[Modified]" in rows[0] and "| MODIFIED |" in rows[-1]
                                           and rows[0].strip() == "ProtosEdit  a.txt  [Modified]")
        self.wait(predicate, pattern)

    def send(self, data):
        os.write(self.master, data)
        if data == b"\x1b":
            self.drain(ESCAPE_PAUSE)

    def finish(self, failed=False, cooperative=True):
        if failed and self.process.poll() is None and cooperative:
            self.diagnostic_interrupt = True
            self.progress("diagnostic cleanup SIGINT (scenario remains failed)")
            self.signal_group(signal.SIGINT)
        deadline = time.monotonic() + (2.0 if failed else self.timeout)
        while self.process.poll() is None:
            if time.monotonic() > deadline:
                self.timedOut = True
                self.failure("cleanup deadline" if failed else "exit deadline")
                if not failed:
                    self.finish(failed=True, cooperative=cooperative)
                    raise Failure("timed out waiting for exit; diagnostic cleanup requested")
                self.signal_group(signal.SIGKILL)
                self.process.wait()
                self.killed = True
                break
            self.pump(0.1)
        self.process.wait()
        deadline = time.monotonic() + 1.0
        while any(not s.closed for s in (self.process.stdout, self.process.stderr)):
            if time.monotonic() > deadline:
                self.progress("standard stream drain deadline")
                break
            self.pump(0.1)
        self.drain(0.2)
        return self.process.returncode


def comparable(attributes):
    iflag, oflag, cflag, lflag, ispeed, ospeed, cc = attributes
    return (iflag, oflag, cflag, lflag, ispeed, ospeed,
            [bytes(c) if isinstance(c, (bytes, bytearray)) else c for c in cc])


# ---- step builders ----------------------------------------------------------

def ready(session):
    session.wait(editing, "initial editor readiness", mode="ready")


def keys(*names):
    """Sends named keys (terminfo sequences) as one phase."""
    def step(session):
        session.boundary("keys " + ", ".join(names))
        for name in names:
            session.send(session.keys[name])
        if session.rows < 2 or session.columns < 4:
            session.progress("observation limit: ignored keys have no visible acknowledgement; final bytes decide")
    return step


def text(value):
    def step(session):
        session.boundary("type " + repr(value))
        for ch in value:
            previous = session.observer.snapshot()
            session.send(ch.encode("utf-8"))
            if session.rows >= 2 and session.columns >= 4:
                session.wait(lambda rows: rows != previous, "typed character visible", mode="redraw")
            else:
                session.progress("observation limit: ignored input has no visible acknowledgement; final bytes decide")
    return step


def command(name):
    """Opens the menu, waits for it, and activates `name` by position."""
    def step(session):
        session.wait(editing, "editing before command", mode="ready")
        if name == "save":
            session.wait(lambda rows: "[Modified]" in rows[0] or "(new file)" in rows[0],
                         "dirty document or new association before Save", mode="ready")
        session.boundary("open Commands for " + name)
        session.send(session.keys["escape"])
        session.wait(lambda rows: selected_entry(rows, "New"), "Commands heading and selected New")
        for index in range(MENU.index(name)):
            session.boundary("Down to " + LABELS[index + 1])
            session.send(session.keys["down"])
            session.wait(lambda rows, label=LABELS[index + 1]: selected_entry(rows, label),
                         "selected " + LABELS[index + 1])
        session.wait(lambda rows: selected_entry(rows, LABELS[MENU.index(name)]),
                     "verify intended entry before Enter", mode="ready")
        session.boundary("activate " + name)
        session.send(session.keys["enter"])
        if name != "quit":
            session.wait(lambda rows: not menu_region(rows), "command menu disappeared")
        # Quit may exit immediately. Its following confirmation or final
        # process result supplies the postcondition without requiring liveness.
    return step


def expect(pattern):
    def step(session):
        session.wait_for(pattern)
    return step


def successful_save(name):
    def step(session):
        session.wait(lambda rows: saved_state(rows, name),
                     "Saved status, Saved footer, association " + name + ", no Modified marker or overlay")
    return step


def resize(rows, columns):
    def step(session):
        previous = session.observer.snapshot()
        if session.rows >= 6 and session.columns >= 20:
            session.restore_confirmation = bool(confirmation_region(previous))
        was_confirmation = getattr(session, "restore_confirmation", False)
        session.boundary("resize to %dx%d" % (rows, columns))
        session.resize(rows, columns)
        if rows < 2 or columns < 4:
            predicate = lambda screen: screen[0].rstrip() == "Enlarge the terminal to continue"[:columns]
        elif rows < 6 or columns < 20:
            # Fixture 19 has numbered lines containing 'line'; decorations do
            # not exist at this geometry. The text is application evidence.
            predicate = lambda screen: any("line" in row for row in screen) and not any("ProtosEdit" in row for row in screen)
        else:
            predicate = (lambda screen: bool(confirmation_region(screen))) if was_confirmation else editing
        session.wait(predicate, "application redraw after resize", mode="redraw")
    return step


def interrupt(session):
    session.progress("explicit interruption scenario: SIGINT")
    session.signal_group(signal.SIGINT)


QUIT = command("quit")
def CONFIRM(session):
    session.wait_for(rb"Unsaved changes")
    region = confirmation_region(session.observer.snapshot())
    # Inspect the button row alone: explanatory text is never a Save button.
    buttons = next((row for row in reversed(region) if "Discard" in row), "")
    unavailable = any("Saving is unavailable" in row for row in region)
    labels = re.findall(r"\b(?:Save|Discard|Cancel)\b", buttons)
    check(labels == (["Cancel", "Discard"] if unavailable else ["Save", "Discard", "Cancel"]),
          "unexpected confirmation button order: " + buttons)
    session.progress("initial focus follows approved button order; focus effect checked by activation, not display attributes")
# With Save available the buttons are Save, Discard, Cancel; without it,
# Cancel, Discard. Discard is second in both.
DISCARD = keys("tab", "enter")
CANCEL_WITH_SAVE = keys("tab", "tab", "enter")


def check(condition, message):
    if not condition:
        raise Failure(message)


def read(directory, name):
    with open(os.path.join(directory, name), "rb") as handle:
        return handle.read()


def ended(result, status=0, restored=True):
    check(result["error"] is None, result["error"] or "")
    check(not result["killed"], "the process had to be killed")
    check(result["status"] == status, "status %r, expected %r" % (result["status"], status))
    if restored:
        check(result["restored"] is True, "terminal attributes were not restored")


def lifecycle_order(path, acquire, restore):
    """Ordered raw capabilities, with bounded memory even for large logs."""
    pending = acquire
    tail = b""
    acquired = False
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                return False
            data = tail + chunk
            position = data.find(pending)
            if position >= 0:
                if acquired:
                    return True
                acquired = True
                data = data[position + len(pending):]
                pending = restore
                if pending in data:
                    return True
            tail = data[-(len(pending) - 1):] if len(pending) > 1 else b""


# ---- scenarios ----------------------------------------------------------------

def scenarios(h):
    def help_without_grants():
        status, out, _ = h.plain("help", [h.options.protos, "run"] + ["Main", "--help"])
        check(status == 0, "status %r" % status)
        check(b"Usage" in out, "help text missing")

    def invalid_arguments():
        status, _, err = h.plain("invalid-arguments", h.host(libraries=False) + ["Main", "--bogus"])
        check(status == 1, "status %r, expected 1" % status)
        check(b"unknown option" in err, "diagnostic missing")

    def invalid_host_arguments():
        # A duplicated --cooperative-interrupt is a launcher usage error.
        argv = [h.options.protos, "run"] + ["--cooperative-interrupt", "--cooperative-interrupt", "Main"]
        status, _, _ = h.plain("invalid-host-arguments", argv)
        check(status == 2, "status %r, expected 2" % status)

    def missing_libraries():
        result = h.interactive("missing-libraries", h.host(libraries=False) + ["Main"], [])
        ended(result, status=1)

    def file_without_filesystem():
        status, _, err = h.plain("file-without-filesystem", h.host() + ["Main", "notes.txt"])
        check(status == 1, "status %r" % status)
        check(b"allow-filesystem" in err, "diagnostic missing")

    def initial_non_regular(name, prepare):
        d = h.directory(name, {"target.txt": b"t"})
        entry = prepare(d)
        status, _, err = h.plain(name, h.host(fs=d) + ["Main", entry])
        check(status == 1, "status %r, expected 1" % status)
        check(b"not a regular file" in err, "diagnostic missing")
        check(read(d, "target.txt") == b"t", "target changed")

    def open_and_quit():
        d = h.directory("open-quit", {"hello.txt": b"hello\n"})
        result = h.interactive("open-quit", h.host(fs=d) + ["Main", "hello.txt"],
                               [ready, QUIT])
        ended(result)
        check(read(d, "hello.txt") == b"hello\n", "file changed")

    def edit_and_save():
        d = h.directory("edit-save", {"a.txt": b"abc\n"})
        result = h.interactive("edit-save", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, text("X"), command("save"), successful_save("a.txt"), QUIT])
        ended(result)
        check(read(d, "a.txt") == b"Xabc\n", "content %r" % read(d, "a.txt"))

    def create_empty():
        d = h.directory("create-empty")
        result = h.interactive("create-empty", h.host(fs=d) + ["Main", "new.txt"],
                               [ready, command("save"), successful_save("new.txt"), QUIT])
        ended(result)
        check(read(d, "new.txt") == b"", "new file missing or not empty")

    def replace_prompt_text(value):
        def verify(session):
            def contents(rows):
                for index, row in enumerate(rows[1:-2], 1):
                    if row.strip() == PROMPT:
                        return any(re.search(r"(?:^|\s)" + re.escape(value) + r"\s*$", line)
                                   for line in rows[index + 1:index + 3])
                return False
            session.wait(contents, "Save as prompt contains " + value, mode="ready")
        return [keys("end"), keys(*["backspace"] * 5), text(value), verify, keys("enter")]

    def save_as():
        d = h.directory("save-as", {"a.txt": b"one"})
        result = h.interactive("save-as", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, text("2"), command("saveAs"), expect(rb"Save as")]
                               + replace_prompt_text("b.txt") + [successful_save("b.txt"), QUIT])
        ended(result)
        check(read(d, "a.txt") == b"one", "source changed")
        check(sorted(os.listdir(d)) == ["a.txt", "b.txt"], "unexpected Save As staging entry")
        check(read(d, "b.txt") == b"2one", "copy %r" % read(d, "b.txt"))

    def save_as_occupied():
        d = h.directory("save-as-occupied", {"a.txt": b"one", "b.txt": b"keep"})
        result = h.interactive("save-as-occupied", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, text("2"), command("saveAs"), expect(rb"Save as")]
                               + replace_prompt_text("b.txt")
                               + [expect(rb"Not saved"), QUIT, CONFIRM, DISCARD])
        ended(result)
        check(read(d, "b.txt") == b"keep", "occupied destination replaced")
        check(read(d, "a.txt") == b"one", "source changed")
        check(sorted(os.listdir(d)) == ["a.txt", "b.txt"], "unexpected occupied Save As staging entry")

    def exact_bytes():
        original = b"\xef\xbb\xbf\xef\xbb\xbfcaf\xc3\xa9 e\xcc\x81 \xe7\x95\x8c \xf0\x9f\x98\x80\r\n\tb\rc\nno-final"
        d = h.directory("exact-bytes", {"u.txt": original})
        result = h.interactive("exact-bytes", h.host(fs=d) + ["Main", "u.txt"],
                               [ready, text("Z"), command("save"), successful_save("u.txt"), QUIT])
        ended(result)
        check(read(d, "u.txt") == b"Z" + original, "bytes %r" % read(d, "u.txt"))

    def external_change():
        d = h.directory("external-change", {"a.txt": b"base"})

        def modify(session):
            with open(os.path.join(d, "a.txt"), "wb") as handle:
                handle.write(b"external")

        result = h.interactive("external-change", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, text("mine "), modify, command("save"),
                                expect(rb"File changed on disk"), keys("escape"), QUIT,
                                CONFIRM, DISCARD])
        ended(result)
        check(read(d, "a.txt") == b"external", "external content not preserved")

    def dirty_cancel():
        d = h.directory("dirty-cancel", {"a.txt": b"a"})
        result = h.interactive("dirty-cancel", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, text("b"), QUIT, CONFIRM, CANCEL_WITH_SAVE,
                                expect(rb"Cancelled"), QUIT, CONFIRM, DISCARD])
        ended(result)
        check(read(d, "a.txt") == b"a", "file changed")

    def dirty_discard():
        d = h.directory("dirty-discard", {"a.txt": b"a"})
        result = h.interactive("dirty-discard", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, text("b"), QUIT, CONFIRM, DISCARD])
        ended(result)
        check(read(d, "a.txt") == b"a", "discarded edit was written")

    def dirty_save():
        d = h.directory("dirty-save", {"a.txt": b"a"})
        result = h.interactive("dirty-save", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, text("b"), QUIT, CONFIRM, keys("enter")])
        ended(result)
        check(read(d, "a.txt") == b"ba", "content %r" % read(d, "a.txt"))

    def rejected_publication(name, **host):
        d = h.directory(name, {"a.txt": b"a"})
        result = h.interactive(name, h.host(fs=d, **host) + ["Main", "a.txt"],
                               [ready, text("b"), command("save"), expect(rb"Not saved"),
                                QUIT, CONFIRM, DISCARD])
        ended(result)
        check(read(d, "a.txt") == b"a", "file changed")
        leftovers = sorted(os.listdir(d))
        check(leftovers == ["a.txt"], "unexpected entries %r" % leftovers)

    def entropy_absent():
        d = h.directory("entropy-absent", {"a.txt": b"a"})
        result = h.interactive("entropy-absent", h.host(fs=d, entropy=False) + ["Main", "a.txt"],
                               [ready, text("b"), command("save"), expect(rb"Save is unavailable"),
                                QUIT, CONFIRM, DISCARD])
        ended(result)
        check(read(d, "a.txt") == b"a", "file changed")

    def quit_dirty_without_entropy():
        d = h.directory("quit-no-entropy", {"a.txt": b"a"})
        # Without Save the first button is Cancel: Enter must cancel.
        result = h.interactive("quit-no-entropy", h.host(fs=d, entropy=False) + ["Main", "a.txt"],
                               [ready, text("b"), QUIT, CONFIRM, expect(rb"Saving is unavailable"),
                                keys("enter"), expect(rb"Cancelled"), QUIT, CONFIRM, DISCARD])
        ended(result)
        check(read(d, "a.txt") == b"a", "file changed")

    def resize_scenario():
        d = h.directory("resize", {"a.txt": b"line\n" * 50})
        result = h.interactive("resize", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, resize(3, 10), resize(1, 2), resize(40, 120),
                                expect(rb"Esc Commands"), text("r"), resize(24, 80), QUIT,
                                CONFIRM, DISCARD])
        ended(result)
        check(read(d, "a.txt") == b"line\n" * 50, "file changed")

    def unfit_confirmation():
        d = h.directory("unfit-confirmation", {"a.txt": b"a"})
        # Live PTY evidence covers refusal and confirmation recovery. The
        # deterministic Presentation tests dispatch Enter while unfit.
        result = h.interactive("unfit-confirmation", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, text("b"), QUIT, CONFIRM, resize(1, 80),
                                resize(24, 80), expect(rb"Unsaved changes"), keys("escape"),
                                expect(rb"Cancelled"), QUIT, CONFIRM, DISCARD])
        ended(result)
        check(read(d, "a.txt") == b"a", "file changed during confirmation recovery and cancellation")

    def geometry_recovery():
        d = h.directory("geometry-recovery", {"a.txt": b"a"})
        # Observe refusal and recovery before editing and saving. Dispatch
        # of ignored text while unfit is covered by Presentation tests.
        result = h.interactive("geometry-recovery", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, resize(1, 3), resize(24, 80),
                                expect(rb"Esc Commands"), text("R"), command("save"),
                                successful_save("a.txt"), QUIT])
        ended(result)
        check(read(d, "a.txt") == b"Ra", "content %r" % read(d, "a.txt"))

    def limit_rejected():
        d = h.directory("limit-rejected", {"big.txt": b"a" * LIMIT})
        result = h.interactive("limit-rejected", h.host(fs=d) + ["Main", "big.txt"],
                               [ready, text("X"), expect(rb"1 MiB limit"), QUIT])
        ended(result)
        check(read(d, "big.txt") == b"a" * LIMIT, "file changed")

    def limit_then_save():
        d = h.directory("limit-save", {"big.txt": b"a" * LIMIT})
        result = h.interactive("limit-save", h.host(fs=d) + ["Main", "big.txt"],
                               [ready, text("X"), expect(rb"1 MiB limit"), keys("delete"),
                                text("X"), command("save"), successful_save("big.txt"), QUIT])
        ended(result)
        check(read(d, "big.txt") == b"X" + b"a" * (LIMIT - 1), "unexpected content")

    def sigint_wait():
        d = h.directory("sigint", {"a.txt": b"a"})
        result = h.interactive("sigint", h.host(fs=d) + ["Main", "a.txt"],
                               [ready, text("unsaved"), interrupt])
        ended(result, status=130)
        check(read(d, "a.txt") == b"a", "interruption saved data")

    def restore_normal():
        result = h.interactive("restore-normal", h.host() + ["Main"], [ready, QUIT])
        ended(result)

    def restore_error():
        # A clipboard that cannot be acquired after the Screen was acquired.
        bogus = "./no-such-wayland-socket"
        check(not os.path.lexists(os.path.join(h.package, bogus)),
              "unexpected Wayland socket fixture")
        if h.keys.problem:
            raise NotRun(h.keys.problem)
        if not (h.keys.smcup and h.keys.rmcup):
            raise NotRun("terminfo lacks sufficient smcup/rmcup lifecycle evidence")
        if any(b"$<" in capability for capability in (h.keys.smcup, h.keys.rmcup)):
            raise NotRun("padded terminfo capabilities cannot supply exact raw lifecycle evidence")
        result = h.interactive("restore-error", h.host() + [
            "Main", "--clipboard-socket=" + bogus, "--clipboard-seat=seat0"], [])
        ended(result, status=1)
        check(lifecycle_order(result["pty_path"], h.keys.smcup, h.keys.rmcup),
              "missing ordered terminal acquisition and restoration capabilities")

    def restore_interrupt():
        result = h.interactive("restore-interrupt", h.host() + ["Main"], [ready, interrupt])
        ended(result, status=130)

    def inconsistent(name, file_name, old, new):
        copy = os.path.join(h.root, name)
        shutil.copytree(h.package, copy)
        target = os.path.join(copy, file_name)
        with open(target) as handle:
            content = handle.read()
        check(old in content, "fixture text %r not found" % old)
        with open(target, "w") as handle:
            handle.write(content.replace(old, new))
        status, _, _ = h.plain(name, [h.options.protos, "run"] + ["Main", "--help"], cwd=copy)
        check(status != 0, "%s was accepted" % name)

    def inconsistent_lock():
        inconsistent("inconsistent-lock", "protos.lock", "6802c5eb", "0000c5eb")
        inconsistent("inconsistent-manifest", "package.toml", 'version = "0.1.0-dev"', 'version = "0.1.1-dev"')

    def host_options_after_main():
        d = h.directory("host-after-main", {"a.txt": b"a"})
        status, _, err = h.plain("host-after-main", h.host() + ["Main", "--allow-filesystem=" + d, "a.txt"])
        check(status == 1, "status %r, expected 1" % status)
        check(b"unknown option" in err, "diagnostic missing")

    def wayland_clipboard():
        if not (h.options.wayland_socket and h.options.wayland_seat):
            raise NotRun("no --wayland-socket/--wayland-seat of a test compositor supplied")
        d = h.directory("wayland", {"a.txt": b"abc"})
        result = h.interactive("wayland", h.host(fs=d) + [
            "Main", "--clipboard-socket=" + h.options.wayland_socket,
            "--clipboard-seat=" + h.options.wayland_seat, "a.txt"],
            [ready, command("mark"), keys("end"), command("systemCopy"), expect(rb"system clipboard"),
             keys("end"), command("systemPaste"), expect(rb"Pasted from the system"),
             command("save"), successful_save("a.txt"), QUIT])
        ended(result)
        check(read(d, "a.txt") == b"abcabc", "content %r" % read(d, "a.txt"))

    def link(d):
        os.symlink("target.txt", os.path.join(d, "link.txt"))
        return "link.txt"

    def subdirectory(d):
        os.mkdir(os.path.join(d, "sub"))
        return "sub"

    return [
        ("01-help-without-grants", help_without_grants),
        ("02-invalid-arguments-status-1", invalid_arguments),
        ("03-invalid-host-arguments-status-2", invalid_host_arguments),
        ("04-missing-library-grants", missing_libraries),
        ("05-file-without-filesystem", file_without_filesystem),
        ("06-open-and-quit", open_and_quit),
        ("07-edit-and-save", edit_and_save),
        ("08-create-empty-file", create_empty),
        ("09-save-as", save_as),
        ("10-save-as-occupied", save_as_occupied),
        ("11-exact-bytes", exact_bytes),
        ("12-external-modification", external_change),
        ("13-dirty-cancel", dirty_cancel),
        ("14-dirty-discard", dirty_discard),
        ("15-dirty-save", dirty_save),
        ("16-portable-publication-rejected", lambda: rejected_publication("portable", fs_mode="portable", assure=False)),
        ("17-reinforced-without-assurance", lambda: rejected_publication("unassured", assure=False)),
        ("18-entropy-absent", entropy_absent),
        ("19-resize", resize_scenario),
        ("20-sigint-ordinary-wait-130", sigint_wait),
        ("21-restore-after-normal-exit", restore_normal),
        ("22-restore-after-error", restore_error),
        ("23-restore-after-interrupt", restore_interrupt),
        ("24-inconsistent-manifest-or-lock", inconsistent_lock),
        ("25-host-options-after-main", host_options_after_main),
        ("26-wayland-clipboard", wayland_clipboard),
        ("27-initial-directory", lambda: initial_non_regular("initial-directory", subdirectory)),
        ("28-initial-symlink", lambda: initial_non_regular("initial-symlink", link)),
        ("29-limit-edit-rejected-session-kept", limit_rejected),
        ("30-limit-valid-edit-then-save", limit_then_save),
        ("31-quit-dirty-without-entropy", quit_dirty_without_entropy),
        ("32-confirmation-unfit-after-resize", unfit_confirmation),
        ("33-interaction-recovers-after-resize", geometry_recovery),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--protos", required=True, help="path to an installed Native Protos launcher")
    parser.add_argument("--results", required=True, help="results directory inside this repository")
    parser.add_argument("--term", default="xterm-256color", help="terminal type given to the Editor")
    parser.add_argument("--timeout", type=float, default=60.0, help="hang detection, seconds")
    parser.add_argument("--wayland-socket", help="socket of a dedicated test compositor")
    parser.add_argument("--wayland-seat", help="seat of the dedicated test compositor")
    parser.add_argument("--only", action="append", default=[], help="run only scenarios containing this text")
    options = parser.parse_args()
    options.protos = os.path.abspath(options.protos)
    options.results = os.path.abspath(options.results)
    if os.path.commonpath([options.results, REPOSITORY]) != REPOSITORY:
        parser.error("--results must be inside the repository: " + REPOSITORY)
    harness = Harness(options)
    if harness.keys.problem:
        print("terminal configuration unavailable: " + harness.keys.problem, flush=True)
    for name, body in scenarios(harness):
        if not selected(name, options.only):
            harness.results.append((name, SKIPPED, "not selected"))
            print("%-8s %s not selected" % (SKIPPED, name))
            continue
        harness.run(name, body)
    sys.exit(0 if harness.summary() else 1)


if __name__ == "__main__":
    main()
