# 5. Multi-document desktop

This tutorial exercises the multi-document desktop using the two existing
runnable examples. From the repository root, copy them into one authorized
working directory (choose a directory with the ordinary access profile
required by the launcher):

```sh
mkdir -p results/local/desktop-example
cp applications/editor/examples/{hello,unicode}.protos results/local/desktop-example/
bin/pedit results/local/desktop-example/hello.protos
```

Choose File / Open... and enter `unicode.protos` in the focused Name
field, or select it in Files and activate it. Both tabs remain open.
The active tab has a distinct color rendition; `* ` means modified,
not active.
Use Window / Next or Previous, or F6 with desktop keys. Open `hello.protos`
again: its existing tab activates rather than creating a duplicate.

Menu items that are unavailable, such as Edit / Copy without a selection,
are shown attenuated, keeping a fainter mnemonic accent, and cannot be
activated.

Choose View / Vertical tabs. Drag the separator left or right and release
(or View / Resize sidebar, arrows, Enter). Try another adjustment and cancel
with Escape. Switch to horizontal tabs and back; the confirmed width remains.

Choose Window / Tile vertically, Tile horizontally, Tile grid and Cascade.
Drag a title to move a window and its visible bottom-right resize grip
to resize it; the grip changes appearance while it is captured. The
keyboard alternatives are Window / Move with arrows and Resize with arrows;
Enter confirms, Escape cancels. Maximize then Restore returns to the retained
arrangement. Select View / Horizontal tabs to return to tabs.

Scroll one document, switch to the other, then return: each retains its own
viewport and its own Insert/Overwrite mode. Select some text, copy it through Edit / Copy, and paste in another
document. Undo in that document does not undo edits in the first.

Modify both documents without saving. Quit and select Discard for one, then
Cancel for the other. Both remain open and modified. Close one through its
own tab close control and cancel: it remains modified. Save each through File /
Save, or explicitly discard. Closing the last document leaves the empty desktop;
File / New remains available. Quit leaves the terminal restored.

Repeat with `bin/pedit --mouse=none` to exercise keyboard-only navigation.
The default drag profile is not needed for any command to be reachable.

The examples are ordinary Protos programs; after saving valid Protos source,
run them with the compatible Native launcher from the repository root:

```sh
protos results/local/desktop-example/hello.protos
protos results/local/desktop-example/unicode.protos
```

Do not interpret the tutorial as proof of final release acceptance. See the
[acceptance guide](../acceptance/README.md) for validation status.
