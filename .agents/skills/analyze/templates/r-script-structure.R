# [NN]_[script_name].R
# Purpose: Draw a supplemental descriptive figure from the preparation stage.
# Input: explorations/<slug>/output/objects/figure_data.csv
# Output: explorations/<slug>/output/figures/fig_main.pdf
# Run from the project root. Record installed package versions in the run log.

library(here)
library(data.table)
library(ggplot2)

# Use the same exploration slug as the producer. Check the resolved project root.
EXPL <- here("explorations", "[slug]", "output")
FIGURE_DIR <- file.path(EXPL, "figures")
input <- file.path(EXPL, "objects", "figure_data.csv")
stopifnot(file.exists(input))
figure_data <- fread(input)
message("Rows read: ", nrow(figure_data))

# Adapt the columns, types, units, grouping and missing-value checks to the
# producer's documented schema before enabling this illustration.
# stopifnot(nrow(figure_data) > 0L, is.numeric(figure_data$period),
#           is.numeric(figure_data$value), !anyDuplicated(figure_data$period),
#           all(is.finite(figure_data$period)), all(is.finite(figure_data$value)))
# chart <- ggplot(figure_data, aes(x = period, y = value)) +
#   geom_line() + labs(x = "Year", y = "Share (%)") + theme_minimal()
# dir.create(FIGURE_DIR, recursive = TRUE, showWarnings = FALSE)
# ggsave(file.path(FIGURE_DIR, "fig_main.pdf"), plot = chart, width = 6, height = 4)

# Keep estimation in the Stata stage unless the task calls for a documented
# deviation or cross-check. A descriptive figure uses the exported data directly.
