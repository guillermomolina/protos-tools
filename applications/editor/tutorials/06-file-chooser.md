# 6. File selection and directory navigation

Prepare an independent authorized directory from the repository root:

    mkdir -p results/local/chooser-example/examples
    cp applications/editor/examples/hello.protos results/local/chooser-example/
    cp applications/editor/examples/unicode.protos results/local/chooser-example/examples/
    cp applications/editor/examples/file-chooser.protos results/local/chooser-example/examples/
    bin/pedit results/local/chooser-example/hello.protos

Choose File / Open... or F3 with desktop keys.
Name receives initial focus.

Enter `examples/` to navigate into the directory.
Enter `unicode.protos` to open the nested file.

Alternatively, use Tab to focus Files, Down to choose an eligible
entry, and Enter to activate it. With desktop keys, Home and End
select the first and last eligible entries.

With mouse input, click an eligible entry to select it and use
Open to activate it. Up returns to the parent within the granted root.

Save As initially proposes the document's relative path.
Replace it with `examples/` to navigate and enter a new name,
such as `café界.protos`, to publish an exclusive copy.

An existing destination must remain unchanged.
Invalid paths and symbolic links cannot bypass filesystem authority.
A failed directory navigation retains the previous admitted location.

Resize the terminal with the chooser open and then restore its size.
Cancel or Escape dismisses the chooser without modifying the document.

Location currently uses `/` for the authorized root, not the host root.
Double-click activation and improved path presentation are follow-up
design work tracked in D303.
