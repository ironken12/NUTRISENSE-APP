# Step 2 of the WHO Anthro check. Run from the repository root:  Rscript ml/anthro_check.R
# Installs WHO's official R package `anthro` from CRAN (free, no account) and scores the synthetic children.
if (!requireNamespace("anthro", quietly = TRUE)) install.packages("anthro", repos = "https://cloud.r-project.org")
library(anthro)
d <- read.csv("ml/out-anthro/grid.csv")
z <- anthro_zscores(sex = ifelse(d$sex == "male", 1, 2), age = d$age_days, is_age_in_month = FALSE,
                    weight = d$weight_kg, lenhei = d$height_cm, measure = d$measure)
d$who_haz <- z$zlen; d$who_waz <- z$zwei; d$who_whz <- z$zwfl
write.csv(d, "ml/out-anthro/grid_who.csv", row.names = FALSE)
cat("anthro", as.character(packageVersion("anthro")), "- wrote ml/out-anthro/grid_who.csv\n")
