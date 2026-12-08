# Example walkthrough

From this example repository, run:

    ./links assign --target paper --label tab:mean --input values.csv --output mean-table.tex
    ./links chain --target paper --label tab:mean --version demo

The second command should fail because the rendering link has no evidence yet. If the GUI already saved this output, add --replace to the first command.

    ./links assign --target paper --label tab:mean --input values.csv --output mean-table.tex --replace --kind receipt --receipt render-receipt.json
    ./links chain --target paper --label tab:mean --version demo

Expect two verified links. The table reads values.csv, which contains the mean 4.0 calculated from 2, 4 and 6 in inputs.json. Use ./links gui to explore the same draft. Use a fresh example directory for a clean trial.
