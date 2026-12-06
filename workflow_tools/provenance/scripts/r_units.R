# Parse definitions and package references without evaluating project code.
args <- commandArgs(TRUE)
source <- readLines(args[1], warn = FALSE)
if (tolower(tools::file_ext(args[1])) == "rmd") {
    inside <- FALSE
    keep <- logical(length(source))
    for (i in seq_along(source)) {
        if (grepl("^\\s*```\\s*\\{r([ ,}]|$)", source[i])) inside <- TRUE
        else if (grepl("^\\s*```\\s*$", source[i])) inside <- FALSE
        else keep[i] <- inside
    }
    source <- source[keep]
}
hex <- function(s) paste(sprintf("%02x", as.integer(charToRaw(enc2utf8(s)))), collapse = "")
for (expr in parse(text = source, keep.source = FALSE)) {
    named <- is.call(expr) && as.character(expr[[1]])[1] %in% c("<-", "=") &&
        is.symbol(expr[[2]]) && is.call(expr[[3]]) && identical(expr[[3]][[1]], as.name("function"))
    name <- if (named) as.character(expr[[2]]) else "<entry>"
    code <- paste(deparse(expr, width.cutoff = 500L), collapse = "\n")
    fields <- if (named) names(as.list(expr[[3]][[2]])) else character()
    cat(hex(name), hex(code), hex(paste(fields, collapse = "\n")), sep = "\t")
    cat("\n")
}
