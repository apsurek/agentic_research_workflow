# Sample mean reproduction

The four synthetic observations in observations.csv have an arithmetic mean
of 5.00. The paper uses the prepared result in mean.tex.

## Compile from prepared inputs

Use a POSIX shell and TeX Live with latexmk and pdfLaTeX. From this directory
run the following command. Choose a new output directory outside the checkout.
The PDF and intermediate files will appear there.

~~~sh
./compile.sh ../paper-output
~~~

## Regenerate the result

This optional step requires Python 3.9 or later with its standard library.
It replaces mean.tex using the supplied CSV. Run it from this directory
before recompiling if the observations change.

~~~sh
python3 -I -B estimate.py observations.csv
~~~

To use an external file, substitute its path for observations.csv. Supply
a single column named value with one decimal number per row. The displayed
mean is rounded to two decimal places.
