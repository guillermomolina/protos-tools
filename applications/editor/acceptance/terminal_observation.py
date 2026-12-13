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
"""Small test-only observer of the Editor's known terminal output."""

import codecs
import ctypes
import re

LIBRARY_IDENTIFIER = "libvterm.so.0 (requires system libvterm 0.3.x)"


class VTermRect(ctypes.Structure):
    _fields_ = [("start_row", ctypes.c_int), ("end_row", ctypes.c_int),
                ("start_col", ctypes.c_int), ("end_col", ctypes.c_int)]


def _load_library():
    library = ctypes.CDLL("libvterm.so.0")
    signatures = {
        "vterm_new": ([ctypes.c_int, ctypes.c_int], ctypes.c_void_p),
        "vterm_free": ([ctypes.c_void_p], None),
        "vterm_set_utf8": ([ctypes.c_void_p, ctypes.c_int], None),
        "vterm_set_size": ([ctypes.c_void_p, ctypes.c_int, ctypes.c_int], None),
        "vterm_input_write": ([ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t], ctypes.c_size_t),
        "vterm_obtain_screen": ([ctypes.c_void_p], ctypes.c_void_p),
        "vterm_screen_enable_altscreen": ([ctypes.c_void_p, ctypes.c_int], None),
        "vterm_screen_reset": ([ctypes.c_void_p, ctypes.c_int], None),
        "vterm_screen_flush_damage": ([ctypes.c_void_p], None),
        "vterm_screen_get_text": ([ctypes.c_void_p, ctypes.POINTER(ctypes.c_char),
                                   ctypes.c_size_t, VTermRect], ctypes.c_size_t),
    }
    for name, (arguments, result) in signatures.items():
        function = getattr(library, name)
        function.argtypes = arguments
        function.restype = result
    return library


try:
    _library = _load_library()
    LIBRARY_PROBLEM = None
except (OSError, AttributeError) as error:
    _library = None
    LIBRARY_PROBLEM = ("%s unavailable or incompatible: %s. Provision system libvterm "
                       "0.3.x with SONAME libvterm.so.0 and make it visible to the "
                       "Linux shared-library loader; then rerun acceptance." %
                       (LIBRARY_IDENTIFIER, error))


class TerminalObservation:
    def __init__(self, rows, columns):
        self._vt = None
        self._screen = None
        self._geometry(rows, columns)
        if LIBRARY_PROBLEM:
            raise RuntimeError(LIBRARY_PROBLEM)
        self.received = 0
        self._utf8 = codecs.getincrementaldecoder(
            "utf-8")(errors="surrogateescape")
        self.rows, self.columns = rows, columns
        self.library_identifier = LIBRARY_IDENTIFIER
        try:
            self._vt = ctypes.c_void_p(_library.vterm_new(rows, columns))
            if not self._vt:
                raise MemoryError("vterm_new allocation failed")
            _library.vterm_set_utf8(self._vt, 1)
            self._screen = ctypes.c_void_p(_library.vterm_obtain_screen(self._vt))
            if not self._screen:
                raise MemoryError("vterm_obtain_screen allocation failed")
            _library.vterm_screen_enable_altscreen(self._screen, 1)
            _library.vterm_screen_reset(self._screen, 1)
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _geometry(rows, columns):
        if (not isinstance(rows, int) or not isinstance(columns, int)
                or not 1 <= rows <= 65535 or not 1 <= columns <= 65535):
            raise ValueError("terminal rows and columns must be integers in 1..65535")

    def _ensure_open(self):
        if not self._vt:
            raise ValueError("TerminalObservation is closed")

    def close(self):
        vt, self._vt = self._vt, None
        self._screen = None  # Borrowed from VTerm; never freed separately.
        if vt:
            _library.vterm_free(vt)

    def feed(self, data):
        self._ensure_open()
        if not isinstance(data, bytes):
            raise TypeError("terminal input must be bytes")
        # Preserve the original bytes, withholding only an incomplete
        # UTF-8 sequence at the end of the current input block.
        pending = self._utf8.getstate()[0]
        self._utf8.decode(data, final=False)
        remaining = self._utf8.getstate()[0]
        payload = pending + data
        if remaining:
            payload = payload[:-len(remaining)]
        if payload:
            consumed = _library.vterm_input_write(
                self._vt, payload, len(payload))
            if consumed != len(payload):
                raise RuntimeError(
                    "libvterm consumed %d of %d terminal bytes"
                    % (consumed, len(payload)))
        self.received += len(data)

    def resize(self, rows, columns):
        self._ensure_open()
        self._geometry(rows, columns)
        _library.vterm_set_size(self._vt, rows, columns)
        self.rows, self.columns = rows, columns

    def snapshot(self):
        self._ensure_open()
        _library.vterm_screen_flush_damage(self._screen)
        capacity = 24 * self.columns + 1
        buffer = ctypes.create_string_buffer(capacity)
        rows = []
        for row in range(self.rows):
            count = _library.vterm_screen_get_text(
                self._screen, buffer, capacity, VTermRect(row, row + 1, 0, self.columns))
            if count > capacity:
                raise RuntimeError("libvterm row text exceeds buffer capacity")
            rows.append(buffer.raw[:count].decode("utf-8", errors="strict"))
        return tuple(rows)

    def matches(self, pattern, rows=None):
        self._ensure_open()
        return any(re.search(pattern, row) for row in
                   (self.snapshot() if rows is None else rows))

    def boundary(self):
        self._ensure_open()
        return self.received, self.snapshot()

    def transitioned(self, boundary, predicate):
        self._ensure_open()
        received, previous = boundary
        return (self.received > received and not predicate(previous)
                and bool(predicate(self.snapshot())))
