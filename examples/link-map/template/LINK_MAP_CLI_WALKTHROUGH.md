# Example walkthrough

Verify the receipt-backed table and the researcher-confirmed table from the example checkout.

    ./links chain --target paper --label tab:mean --version demo
    ./links chain --target paper --label tab:captioned --version demo

Inspect the first link in each result. The first table has a render receipt. The second lists caption.txt as an additional input and points to a saved fictional researcher statement. Both use values.csv and the same estimation receipt.

To practice recovery, downgrade the first rendering link to a lead. The chain check should fail.

    ./links assign --target paper --label tab:mean --input values.csv --output mean-table.tex --replace
    ./links chain --target paper --label tab:mean --version demo

Restore the run receipt and repeat the check.

    ./links assign --target paper --label tab:mean --input values.csv --output mean-table.tex --replace --kind receipt --receipt render-receipt.json
    ./links chain --target paper --label tab:mean --version demo
