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
"""Synthetic byte regressions; never launches Protos."""

import unittest

from terminal_observation import TerminalObservation
from editor_pty import (
    FAIL, NOT_RUN, PASS, SKIPPED, selected, successful_results,
    active_tab as desktop_active_tab,
    editing as desktop_editing,
    saved_state as desktop_saved_state,
    selected_entry as desktop_selected_entry,
    confirmation_region as desktop_confirmation_region,
    button_labels as desktop_button_labels,
    prompt_region as desktop_prompt_region,
)
from replay_terminal_evidence import (
    LABELS, confirmation_region, editing, menu_region,
    saved_state, selected_entry,
)


HEADING = "Commands  Up/Down, Enter runs, Esc closes"


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.observation = TerminalObservation(8, 80)
        self.addCleanup(self.observation.close)

    def feed(self, data):
        self.observation.feed(data)

    def menu(self, entry):
        self.feed(("\x1b[2;1H" + HEADING + "\x1b[3;1H" + entry).encode())
        return self.observation.snapshot()

    def saved(self):
        self.feed(b"\x1b[1;1H ProtosEdit  a.txt\x1b[K"
                  b"\x1b[7;1HSaved a.txt\x1b[K"
                  b"\x1b[8;1HEsc Commands | Saved | Mark off\x1b[K")

    def test_delete_character_save(self):
        self.feed(b"Opened a.txt\rSav\x1b[1P")
        self.assertEqual(self.observation.snapshot()[0].rstrip(), "Saved a.txt")

    def test_save_split_chunks(self):
        for data in (b"Opened a.txt", b"\r", b"S", b"av", b"\x1b[", b"1", b"P"):
            self.feed(data)
        self.assertEqual(self.observation.snapshot()[0].rstrip(), "Saved a.txt")

    def test_csi_every_boundary(self):
        sequence = b"\x1b[1P"
        for boundary in range(len(sequence) + 1):
            with self.subTest(boundary=boundary):
                observer = TerminalObservation(2, 20)
                self.addCleanup(observer.close)
                observer.feed(b"Opened a.txt\rSav")
                observer.feed(sequence[:boundary])
                observer.feed(sequence[boundary:])
                self.assertEqual(observer.snapshot()[0].rstrip(), "Saved a.txt")
                observer.close()

    def test_utf8_split(self):
        self.feed(b"caf\xc3")
        self.feed(b"\xa9")
        self.assertEqual(self.observation.snapshot()[0].rstrip(), "café")

    def test_cursor_partial_overwrite(self):
        self.feed(b"abcdef\x1b[1;3HXY")
        self.assertEqual(self.observation.snapshot()[0].rstrip(), "abXYef")

    def test_erasure_removes_marker(self):
        self.feed(b"name [Modified]\x1b[1;5H\x1b[K")
        self.assertFalse(self.observation.matches(r"\[Modified\]"))

    def test_unchanged_cells_survive(self):
        self.feed(b"abcdef\rX")
        self.assertEqual(self.observation.snapshot()[0].rstrip(), "Xbcdef")

    def test_history_not_current(self):
        self.feed(b"Saved a.txt\r\x1b[KNot saved")
        self.assertFalse(self.observation.matches(r"^Saved a.txt"))

    def test_no_cross_row_matches(self):
        self.feed(b"Saved\r\nfile")
        self.assertFalse(self.observation.matches(r"Saved\s+file"))

    def test_footer_is_not_heading(self):
        self.feed(b"\x1b[8;1HEsc Commands | Saved | Mark off")
        self.assertFalse(menu_region(self.observation.snapshot()))

    def test_actual_menu(self):
        rows = self.menu("> New")
        self.assertTrue(menu_region(rows))
        self.assertTrue(selected_entry(rows, "New"))

    def test_available_entry(self):
        self.assertTrue(selected_entry(self.menu("> Save"), "Save", True))

    def test_unavailable_entry(self):
        rows = self.menu(">-Save  (unavailable)")
        self.assertTrue(selected_entry(rows, "Save", False))
        self.assertFalse(selected_entry(rows, "Save", True))

    def test_save_not_save_as(self):
        rows = self.menu("> Save As...")
        self.assertTrue(selected_entry(rows, "Save As..."))
        self.assertFalse(selected_entry(rows, "Save"))

    def test_mark_labels(self):
        for label in ("Set mark", "Clear mark"):
            self.feed(b"\x1b[2J")
            self.assertTrue(selected_entry(self.menu("> " + label), LABELS[9]))

    def test_stale_status_not_progress(self):
        self.saved()
        phase = self.observation.boundary()
        self.feed(b"\x1b[3;1Hunrelated change")
        self.assertFalse(self.observation.transitioned(phase, lambda rows: saved_state(rows, "a.txt")))

    def test_compound_save_transition(self):
        self.feed(b"\x1b[1;1H ProtosEdit  a.txt  [Modified]"
                  b"\x1b[8;1HEsc Commands | MODIFIED | Mark off")
        phase = self.observation.boundary()
        self.saved()
        self.assertTrue(self.observation.transitioned(phase, lambda rows: saved_state(rows, "a.txt")))

    def test_resize_is_not_output(self):
        phase = self.observation.boundary()
        self.observation.resize(1, 2)
        self.assertEqual(self.observation.received, phase[0])
        self.assertFalse(self.observation.transitioned(phase, lambda rows: len(rows) == 1))

    def test_resize_with_redraw(self):
        phase = self.observation.boundary()
        self.observation.resize(1, 3)
        self.feed(b"\x1b[H\x1b[2JEnl")
        self.assertTrue(self.observation.transitioned(phase, lambda rows: rows[0] == "Enl"))

    def test_clipped_refusal(self):
        self.observation.resize(1, 2)
        self.feed(b"En")
        self.assertEqual(self.observation.snapshot(), ("En",))

    def test_selection_results(self):
        self.assertTrue(selected("07-edit-and-save", ["07-"]))
        self.assertFalse(selected("08-create", ["07-"]))
        self.assertTrue(successful_results([("07", PASS, ""), ("08", SKIPPED, "")]))
        for status in (NOT_RUN, FAIL):
            self.assertFalse(successful_results([("07", status, ""), ("08", SKIPPED, "")]))
        self.assertFalse(successful_results([("07", SKIPPED, "")]))
        self.assertFalse(successful_results([]))

    def test_recorded_ncurses_save_and_footer(self):
        self.feed(b"\x1b[1;1H Protos Editor  a.txt  [Modified]"
                  b"\x1b[7;1HOpened a.txt"
                  b"\x1b[8;1HEsc Commands | MODIFIED | Mark off")
        phase = self.observation.boundary()
        for chunk in (b"\x1b[7;1H", b"Sav\x1b[1P", b"\x1b[1;22H\x1b[K",
                      b"\x1b[8;16HSav", b"ed | Mark off\x1b[K"):
            self.feed(chunk)
        self.assertEqual(self.observation.snapshot()[6].rstrip(), "Saved a.txt")
        self.assertTrue(self.observation.transitioned(phase, lambda rows: saved_state(rows, "a.txt", header="Protos Editor")))

    def test_menu_pagination_and_region(self):
        self.feed(("\x1b[2;1H" + HEADING + "  (2/3)\x1b[3;1H> Quit").encode())
        self.assertTrue(selected_entry(self.observation.snapshot(), "Quit"))
        self.feed(b"\x1b[2J\x1b[1;1H> Quit")
        self.assertFalse(selected_entry(self.observation.snapshot(), "Quit"))

    def test_save_requires_all_decorations_and_no_overlay(self):
        self.saved()
        self.menu("> New")
        self.assertFalse(saved_state(self.observation.snapshot(), "a.txt"))

    def test_confirmation_not_document_or_footer(self):
        self.feed(b"\x1b[1;1HUnsaved changes\x1b[8;1HUnsaved changes")
        self.assertFalse(confirmation_region(self.observation.snapshot()))
        self.feed(b"\x1b[5;1HUnsaved changes:\x1b[6;1HCancel Discard")
        self.assertTrue(confirmation_region(self.observation.snapshot()))


# The region/cursor/scroll/reset bytes are the recorded ncurses operations,
# with small synthetic surrounding screens rather than copied runtime logs.
SCROLL_THREE = b"\x1b[3;22r\x1b[3;1H\x1b[3T\x1b[1;24r"
SCROLL_SEVEN = b"\x1b[3;22r\x1b[3;1H\x1b[7T\x1b[1;24r"
CANCEL_TAIL = (SCROLL_SEVEN + b"\x1b[2;4H\x1b(B\x1b[0;7ma\r\x1b[23d"
               b"\x1b(B\x1b[mCancelled\x1b[K\x1b[24;80H")


class LibvtermTests(unittest.TestCase):
    def observer(self, rows=24, columns=80):
        observer = TerminalObservation(rows, columns)
        self.addCleanup(observer.close)
        return observer

    def numbered_screen(self):
        observer = self.observer()
        for row in range(1, 25):
            observer.feed(("\x1b[%d;1Hr%02d" % (row, row)).encode())
        return observer

    def overlay(self, kind):
        observer = self.observer()
        observer.feed(b"\x1b[1;1H Protos Editor  a.txt  [Modified]"
                      b"\x1b[2;1H1 ba\x1b[23;1HOpened a.txt"
                      b"\x1b[24;1HEsc Commands | MODIFIED | Mark off")
        if kind == "prompt":
            observer.feed(b"\x1b[19;1HLn 1 Col 2"
                          b"\x1b[20;1HSave as  (Enter confirms, Esc cancels)"
                          b"\x1b[21;1H1 b.txt\x1b[22;1HLn 1 Col 6")
        else:
            observer.feed(b"\x1b[15;1HLn 1 Col 2\x1b[16;1HUnsaved changes:"
                          b"\x1b[17;1HThe document has unsaved changes."
                          b"\x1b[21;1H > Save <   [ Discard ]   [ Cancel ]")
        return observer

    def test_scroll_three_restricted_region(self):
        observer = self.numbered_screen()
        observer.feed(SCROLL_THREE)
        rows = observer.snapshot()
        self.assertEqual(tuple(row.rstrip() for row in rows[2:5]), ("", "", ""))
        self.assertEqual(rows[5].rstrip(), "r03")
        self.assertEqual(rows[21].rstrip(), "r19")

    def test_scroll_seven_restricted_region(self):
        observer = self.numbered_screen()
        observer.feed(SCROLL_SEVEN)
        rows = observer.snapshot()
        self.assertTrue(all(not row.strip() for row in rows[2:9]))
        self.assertEqual(rows[9].rstrip(), "r03")
        self.assertEqual(rows[21].rstrip(), "r15")

    def test_scroll_up_restricted_region(self):
        observer = self.numbered_screen()
        observer.feed(b"\x1b[3;22r\x1b[3;1H\x1b[3S\x1b[1;24r")
        rows = observer.snapshot()
        self.assertEqual(rows[2].rstrip(), "r06")
        self.assertEqual(rows[18].rstrip(), "r22")
        self.assertTrue(all(not row.strip() for row in rows[19:22]))

    def test_scroll_preserves_outside_rows(self):
        for sequence in (SCROLL_THREE, SCROLL_SEVEN,
                         b"\x1b[3;22r\x1b[3S\x1b[1;24r"):
            with self.subTest(sequence=sequence):
                observer = self.numbered_screen()
                before = observer.snapshot()
                observer.feed(sequence)
                after = observer.snapshot()
                self.assertEqual(after[:2], before[:2])
                self.assertEqual(after[22:], before[22:])
                observer.close()

    def test_fragmented_scroll_every_boundary(self):
        for sequence in (SCROLL_THREE, SCROLL_SEVEN,
                         b"\x1b[3;22r\x1b[3;1H\x1b[3S\x1b[1;24r"):
            whole = self.numbered_screen()
            whole.feed(sequence)
            expected = whole.snapshot()
            whole.close()
            for boundary in range(len(sequence) + 1):
                with self.subTest(sequence=sequence, boundary=boundary):
                    observer = self.numbered_screen()
                    observer.feed(sequence[:boundary])
                    observer.feed(sequence[boundary:])
                    self.assertEqual(observer.snapshot(), expected)
                    observer.close()

    def test_save_as_overlay_disappears(self):
        observer = self.overlay("prompt")
        observer.feed(b"\x1b[2;1H1 2one")
        self.assertFalse(editing(observer.snapshot()))
        boundary = observer.boundary()
        observer.feed(SCROLL_THREE + b"\x1b[1;17H\x1b(B\x1b[0;7m\x1b[36mb"
                      b"\x1b[24G          \x1b[2;4H\x1b[31mo\r\x1b[23d"
                      b"\x1b[39m\x1b(B\x1b[mSaved b.txt\x1b[K"
                      b"\x1b[24;16H\x1b(B\x1b[0;7mSaved | Mark off   \x1b[80G\x1b(B\x1b[m")
        self.assertTrue(observer.transitioned(boundary, lambda rows: saved_state(rows, "b.txt", header="Protos Editor")))
        self.assertFalse(observer.matches(r"Save as  \(Enter confirms"))

    def test_failed_save_as_preserves_dirty_status(self):
        observer = self.overlay("prompt")
        observer.feed(SCROLL_THREE + b"\x1b[23;1H! Not saved: b.txt exists (observed after the attempt)\x1b[K")
        rows = observer.snapshot()
        self.assertTrue(editing(rows))
        self.assertEqual(rows[0].strip(), "Protos Editor  a.txt  [Modified]")
        self.assertIn("| MODIFIED |", rows[-1])
        self.assertEqual(rows[-2].strip(), "! Not saved: b.txt exists (observed after the attempt)")
        self.assertFalse(observer.matches(r"Save as  \(Enter confirms"))

    def test_confirmation_disappears_cancelled_preserved(self):
        observer = self.overlay("confirmation")
        self.assertTrue(confirmation_region(observer.snapshot()))
        boundary = observer.boundary()
        observer.feed(CANCEL_TAIL)
        self.assertTrue(observer.transitioned(boundary, editing))
        self.assertFalse(confirmation_region(observer.snapshot()))
        self.assertEqual(observer.snapshot()[-2].strip(), "Cancelled")
        self.assertIn("| MODIFIED |", observer.snapshot()[-1])

    def test_alternate_screen_entry_exit(self):
        observer = self.observer()
        observer.feed(b"primary\x1b[?1049h\x1b[Halternate")
        self.assertEqual(observer.snapshot()[0].rstrip(), "alternate")
        observer.feed(b"\x1b[?1049l")
        self.assertEqual(observer.snapshot()[0].rstrip(), "primary")

    def test_resize_active_alternate_screen(self):
        observer = self.observer()
        observer.feed(b"\x1b[?1049h\x1b[Halternate")
        received = observer.received
        observer.resize(12, 40)
        self.assertEqual(observer.received, received)
        self.assertEqual(len(observer.snapshot()), 12)
        self.assertEqual(observer.snapshot()[0].rstrip(), "alternate")
        observer.feed(b"\x1b[12;1Hlast")
        self.assertEqual(observer.snapshot()[-1].rstrip(), "last")
        observer.feed(b"\x1b[?1049l")
        self.assertEqual(len(observer.snapshot()), 12)

    def test_wide_and_combining_utf8(self):
        observer = self.observer()
        data = "界e\u0301 Z".encode("utf-8")
        for byte in data:
            observer.feed(bytes([byte]))
        self.assertEqual(observer.snapshot()[0].rstrip(), "界e\u0301 Z")
        # Column 3 is 'e' after the two-cell wide glyph. Extraction still
        # returns Unicode text; the test never slices it by cell index.
        observer.feed(b"\x1b[1;3HX")
        self.assertEqual(observer.snapshot()[0].rstrip(), "界X Z")

    def test_close_idempotent_and_rejects_reuse(self):
        observer = self.observer()
        boundary = observer.boundary()
        observer.close()
        observer.close()
        for operation in (lambda: observer.feed(b"x"), lambda: observer.resize(2, 4),
                          observer.snapshot, observer.boundary,
                          lambda: observer.matches("x", ("x",)),
                          lambda: observer.transitioned(boundary, lambda rows: True)):
            with self.assertRaises(ValueError):
                operation()

    def test_two_observers_are_independent(self):
        first, second = self.observer(), self.observer()
        first.feed(b"first\x00")
        second.feed(b"second")
        self.assertEqual(first.received, 6)
        self.assertEqual(first.snapshot()[0].rstrip(), "first")
        self.assertEqual(second.snapshot()[0].rstrip(), "second")
        first.close()
        second.feed(b"!")
        self.assertEqual(second.snapshot()[0].rstrip(), "second!")


class DesktopObservationTests(unittest.TestCase):
    def screen(self, *body, status="Saved | Mark off | Saved a.txt",
               heading=" File  Edit  Search  View  Window  Help "):
        observer = TerminalObservation(12, 100)
        self.addCleanup(observer.close)

        rows = [heading] + list(body)

        for index, row in enumerate(rows, 1):
            observer.feed(
                ("\x1b[%d;1H" % index + row).encode("utf-8")
            )

        observer.feed(
            ("\x1b[12;1H" + status).encode("utf-8")
        )

        return observer

    def test_desktop_save_requires_exact_clean_active_tab(self):
        clean = self.screen("*a.txt x| b.txt x|")
        self.assertTrue(
            desktop_saved_state(clean.snapshot(), "a.txt")
        )

        dirty = self.screen("** a.txt x| b.txt x|")
        self.assertFalse(
            desktop_saved_state(dirty.snapshot(), "a.txt")
        )

        inactive = self.screen(" a.txt x|*b.txt x|")
        self.assertFalse(
            desktop_saved_state(inactive.snapshot(), "a.txt")
        )

    def test_desktop_saved_status_does_not_match_another_path(self):
        observer = self.screen(
            "*a.txt x|",
            status="Saved | Mark off | Saved b.txt",
        )

        self.assertFalse(
            desktop_saved_state(observer.snapshot(), "a.txt")
        )

    def test_desktop_selected_save_with_function_key(self):
        observer = self.screen(
            "|> Save       F2|",
            heading="[File] Edit  Search  View  Window  Help",
        )

        rows = observer.snapshot()

        self.assertTrue(
            desktop_selected_entry(rows, "Save", True)
        )
        self.assertFalse(
            desktop_selected_entry(rows, "Save", False)
        )
        self.assertFalse(desktop_editing(rows))

    def test_desktop_disabled_menu_item_marker(self):
        observer = self.screen(
            "|>!Save       F2|",
            heading="[File] Edit  Search  View  Window  Help",
        )

        rows = observer.snapshot()

        self.assertTrue(
            desktop_selected_entry(rows, "Save", False)
        )
        self.assertFalse(
            desktop_selected_entry(rows, "Save", True)
        )

    def test_desktop_save_as_is_not_save(self):
        observer = self.screen(
            "|> Save As...   |",
            heading="[File] Edit  Search  View  Window  Help",
        )

        rows = observer.snapshot()

        self.assertTrue(
            desktop_selected_entry(rows, "Save As...", True)
        )
        self.assertFalse(
            desktop_selected_entry(rows, "Save")
        )

    def test_desktop_document_text_does_not_become_a_menu(self):
        observer = self.screen(
            "*a.txt x|",
            "|> Save       F2|",
        )

        self.assertFalse(
            desktop_selected_entry(observer.snapshot(), "Save")
        )
        self.assertTrue(desktop_editing(observer.snapshot()))

    def test_desktop_prompt_excludes_saved_state(self):
        observer = self.screen(
            "*a.txt x|",
            "",
            "| Save As |",
            "| Enter confirms; Escape cancels |",
            "| b.txt |",
        )

        rows = observer.snapshot()

        self.assertTrue(desktop_prompt_region(rows))
        self.assertFalse(desktop_editing(rows))
        self.assertFalse(desktop_saved_state(rows, "a.txt"))

    def test_desktop_confirmation_exact_button_order(self):
        observer = self.screen(
            "** a.txt x|",
            "",
            "| Unsaved changes |",
            "| * a.txt |",
            "| Save changes before continuing? |",
            "| > Save <  [ Discard ]  [ Cancel ] |",
            status="MODIFIED | Mark off | Opened a.txt",
        )

        rows = observer.snapshot()
        region = desktop_confirmation_region(rows)

        self.assertTrue(region)
        self.assertEqual(
            desktop_button_labels(region),
            ["Save", "Discard", "Cancel"],
        )
        self.assertFalse(desktop_editing(rows))

    def test_desktop_confirmation_without_save(self):
        observer = self.screen(
            "** a.txt x|",
            "",
            "| Unsaved changes |",
            "| * a.txt |",
            "| Save changes before continuing? |",
            "| > Cancel <  [ Discard ] |",
            status="MODIFIED | Mark off | Opened a.txt",
        )

        self.assertEqual(
            desktop_button_labels(
                desktop_confirmation_region(observer.snapshot())
            ),
            ["Cancel", "Discard"],
        )

    def test_desktop_empty_membership_is_live(self):
        observer = self.screen("", status="No documents")

        self.assertTrue(desktop_editing(observer.snapshot()))
        self.assertFalse(
            desktop_active_tab(observer.snapshot(), "a.txt")
        )

    def test_desktop_stale_saved_status_is_not_a_transition(self):
        observer = self.screen("*a.txt x|")
        boundary = observer.boundary()

        observer.feed(b"\x1b[4;1Hunrelated")

        self.assertFalse(
            observer.transitioned(
                boundary,
                lambda rows: desktop_saved_state(rows, "a.txt"),
            )
        )


if __name__ == "__main__":
    unittest.main()
