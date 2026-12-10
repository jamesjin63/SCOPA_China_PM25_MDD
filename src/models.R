library(data.table)
library(lme4)
library(splines)
library(lubridate)
args <- commandArgs(trailingOnly = TRUE)
MO <- args[1]
d <- fread(file.path(MO, "participants.csv"))
d[, date := as.IDate(date)]
for (v in c("edu", "income_q", "dow", "site_name", "ym", "region")) set(d, j = v, value = factor(d[[v]]))
d[, `:=`(phq_ge5 = as.integer(phq9_score_0_27 >= 5), gad_ge5 = as.integer(gad7_score_0_21 >= 5))]
for (v in c("fish_oil", "VitaminB", "VitaminD", "Compound_vitamin", "mineral_element"))
  set(d, j = paste0("sup_", v), value = fcase(d[[v]] == 1, "yes", d[[v]] == 2, "no"))
d[, `:=`(
  occ4 = fcase(occupation == 9, "retired", occupation == 12, "unemployed", occupation == 5, "farming", !is.na(occupation), "other"),
  marr3 = fcase(marriage == 1, "married", marriage == 4, "widowed", !is.na(marriage), "other"),
  smoke3 = fcase(current_smoking %in% 1:2, "current", current_smoking == 3 & past_smoking %in% 1:2, "former", current_smoking == 3, "never"),
  shs2 = fcase(others_smoke_Last_12_months %in% 1:2, "weekly+", !is.na(others_smoke_Last_12_months), "less"),

  drink3 = factor(drinking_times),
  solid2 = fcase(cook == 2, "no", Cooking_fuel_4 == 1 | Cooking_fuel_5 == 1, "yes", cook == 1 & !is.na(Cooking_fuel_4), "no"),
  hood3 = fcase(cook == 2, "does not cook", kitchen_ventilator == 1, "hood", kitchen_ventilator %in% 2:3, "no hood/unknown"),
  heat5 = fcase(heating_way == 5, "central", heating_way == 1, "none", heating_way == 3, "coal stove", heating_way == 4, "electric",
                heating_way == 2, "household gas", heating_way %in% 6:7, "other/unknown"))]

PREC <- c("occ4","marr3","smoke3","shs2","drink3","sup_fish_oil","sup_VitaminB","sup_VitaminD","sup_Compound_vitamin","sup_mineral_element","solid2","hood3","heat5")
for (v in PREC) set(d, j = v, value = factor(d[[v]]))
d[, complete3 := complete.cases(d[, PREC, with=FALSE])]
pmm <- fread(file.path(MO, "monthly.csv"))[, .(site_name, year_month, pm = pm25_monthly_ug_m3)]
pmm[, idx := as.integer(substr(year_month, 1, 4)) * 12L + as.integer(substr(year_month, 6, 7))]
setkey(pmm, site_name, idx)
sm_keys <- unique(d[, .(site_name = as.character(site_name), idx = year(date) * 12L + month(date))])
yr_mean <- function(s, i, from, to) { v <- pmm[.(s, (i - to):(i - from)), pm]; if (length(v) != 12 || anyNA(v)) NA_real_ else mean(v) }
sm_keys[, `:=`(pm25_y0 = mapply(yr_mean, site_name, idx, 1, 12), pm25_y1 = mapply(yr_mean, site_name, idx, 13, 24),
               pm25_y2 = mapply(yr_mean, site_name, idx, 25, 36))]
d[, idx := year(date) * 12L + month(date)]
d <- merge(d, sm_keys, by = c("site_name", "idx"), all.x = TRUE, sort = FALSE)
d[, site_name := factor(site_name)]

d[, `:=`(pm25_chg1 = pm25_y1 - pm25_y0, pm25_chg2 = pm25_y2 - pm25_y0)]
stopifnot(!anyNA(d[, .(pm25_y0, pm25_y1, pm25_y2)]))

POLL <- c("pm25", "no2", "o3")
WIN <- data.table(w = c("cum_month12", "cum_month06", "cum_month03", "cum_month01", "ma1_14", "ma1_7", "ma1_3", "lag1"),
                  label = c("1 year", "6 months", "3 months", "1 month", "2 weeks", "1 week", "3 days", "1 day"),
                  months = c(12, 6, 3, 1, NA, NA, NA, NA), days = c(NA, NA, NA, NA, 14, 7, 3, 1))

OUT <- data.table(bin = c("phq_ge5","gad_ge5"))
xcol <- function(k,w) paste0(k,"_",w)
COV0 <- ""; FIX0 <- ""
COV1 <- "dow + ns(tmp, df = 3)"; FIX1 <- "ym"
COV2 <- "age + female + edu + income_q + urban + dow + ns(tmp, df = 3)"
COV3 <- paste(COV2, "+", paste(PREC, collapse = " + "))

FIX <- "region + ym"; RE <- "(1 | site_name)"
G <- uniqueN(d$site_name); DFT <- G - 1; CR <- qt(.975, DFT)

GC <- glmerControl(calc.derivs = FALSE, check.rankX = "silent.drop.cols")
IQRS <- rbindlist(lapply(POLL, function(p) rbindlist(lapply(WIN$w, function(w) data.table(pollutant = p, w = w, iqr = IQR(d[[xcol(p, w)]]))))))
iqr_of <- function(pp, ww) IQRS[pollutant == pp & w == ww, iqr]

prep <- function(p, w, y, data = d) {
  dd <- copy(data)

  dd[, `:=`(xraw = get(xcol(p,w)), tmp = get(xcol("temperature",w)))]
  dd <- dd[!is.na(get(y)) & !is.na(xraw) & !is.na(tmp)]
  dd[, xi := xraw / iqr_of(p, w)]

  dd
}
rhs_of <- function(rhs_x, cov, fix, extra) paste(c(rhs_x, cov, fix, extra)[nzchar(c(rhs_x, cov, fix, extra))], collapse = " + ")
fitg <- function(dd, y, rhs_x, cov = COV2, fix = FIX, re = RE, extra = "") {
  rhs <- rhs_of(rhs_x, cov, fix, extra)
  glmer(as.formula(paste(y, "~", rhs, "+", re)), dd, family = binomial(), nAGQ = 0, control = GC)
}

row_m <- function(m, term, expo) {
  ct <- summary(m)$coefficients; b <- ct[term, 1]; se <- ct[term, 2]
  r <- data.table(est = b, se = se, lo = b - CR * se, hi = b + CR * se, p = 2 * pt(-abs(b / se), DFT), n = nobs(m))
  if (expo) r[, `:=`(est = exp(est), lo = exp(lo), hi = exp(hi))]
  r
}

wald <- function(m, L) {
  b <- fixef(m); V <- as.matrix(vcov(m)); Lb <- L %*% b[colnames(L)]
  W <- as.numeric(t(Lb) %*% solve(L %*% V[colnames(L), colnames(L)] %*% t(L)) %*% Lb)
  pf(W / nrow(L), nrow(L), DFT, lower.tail = FALSE)
}
per10 <- function(r, iq, expo) {
  f <- 10 / iq
  if (expo) r[, `:=`(est10 = exp(log(est) * f), lo10 = exp(log(lo) * f), hi10 = exp(log(hi) * f))]
  else r[, `:=`(est10 = est * f, lo10 = lo * f, hi10 = hi * f)]
  r[, iqr := iq][]
}

main <- list()
for (i in seq_len(nrow(OUT))) for (p in POLL) for (w in WIN$w) {
  o <- OUT[i]; iq <- iqr_of(p, w)
  db <- prep(p, w, o$bin)
  put <- function(model, outcome, r, family, ...) main[[length(main) + 1]] <<- cbind(outcome = outcome, pollutant = p, w = w, model = model, family = family,
                                                                                  per10(r, iq, family == "binomial"), ...)
  ev <- function(dd, b) sum(dd[[b]])
  m2 <- fitg(db, o$bin, "xi"); put("Model 2", o$bin, row_m(m2, "xi", TRUE), "binomial", events = ev(db, o$bin))
  put("Model 0", o$bin, row_m(fitg(db, o$bin, "xi", COV0, FIX0), "xi", TRUE), "binomial", events = ev(db, o$bin))
  put("Model 1", o$bin, row_m(fitg(db, o$bin, "xi", COV1, FIX1), "xi", TRUE), "binomial", events = ev(db, o$bin))
  d3 <- db[complete3 == TRUE]; put("Model 3", o$bin, row_m(fitg(d3, o$bin, "xi", COV3), "xi", TRUE), "binomial", events = ev(d3, o$bin))

}
main <- rbindlist(main, fill = TRUE)

main[, q_fdr := p.adjust(p, "BH"), by = model]
fwrite(main, file.path(MO, "main_windows.csv"), bom = TRUE)

rcs_basis <- function(x, kn) {
  k <- length(kn); B <- matrix(x, ncol = 1); tp <- function(u) pmax(u, 0)^3
  for (j in 1:(k - 2)) B <- cbind(B, (tp(x - kn[j]) - tp(x - kn[k - 1]) * (kn[k] - kn[j]) / (kn[k] - kn[k - 1]) +
                                    tp(x - kn[k]) * (kn[k - 1] - kn[j]) / (kn[k] - kn[k - 1])) / (kn[k] - kn[1])^2)
  colnames(B) <- paste0("s", seq_len(ncol(B))); B
}
curves <- list(); stests <- list()
for (b in OUT$bin) for (p in POLL) for (w in c("ma1_7","ma1_14")) {
  dd <- prep(p, w, b); kn <- quantile(dd$xraw, c(.1, .5, .9)); dd <- cbind(dd, rcs_basis(dd$xraw, kn))
  m <- fitg(dd, b, "s1 + s2")
  po <- wald(m, `colnames<-`(diag(2), c("s1", "s2"))); pn <- wald(m, matrix(1, 1, 1, dimnames = list(NULL, "s2")))
  ref <- quantile(dd$xraw, .05); grid <- seq(quantile(dd$xraw, .01), quantile(dd$xraw, .99), length.out = 100)
  Gm <- rcs_basis(grid, kn) - matrix(rcs_basis(ref, kn), length(grid), 2, byrow = TRUE)
  bb <- fixef(m)[c("s1", "s2")]; V <- as.matrix(vcov(m))[c("s1", "s2"), c("s1", "s2")]
  fit <- as.numeric(Gm %*% bb); se <- sqrt(rowSums((Gm %*% V) * Gm))
  curves[[length(curves) + 1]] <- data.table(outcome = b, pollutant = p, w = w, x = grid, or = exp(fit), lo = exp(fit - CR * se), hi = exp(fit + CR * se))
  stests[[length(stests) + 1]] <- data.table(outcome = b, pollutant = p, w = w, p_overall = po, p_nonlinear = pn, ref = ref, knots = paste(round(kn, 1), collapse = " / "))
}
fwrite(rbindlist(curves), file.path(MO, "spline_curves.csv"), bom = TRUE)
fwrite(rbindlist(stests), file.path(MO, "spline_tests.csv"), bom = TRUE)

CH <- data.table(v = c("pm25_chg1", "pm25_chg2"), base = c("pm25_y1", "pm25_y2"))
chg <- list(); chgq <- list()

for (yy in OUT$bin) for (k in 1:2) {
  bin <- TRUE
  dd <- d[!is.na(get(yy))]; iq <- IQR(d[[CH$v[k]]]); iqb <- IQR(d[[CH$base[k]]])
  dd[, `:=`(xc = get(CH$v[k]) / iq, xbase = get(CH$base[k]) / iqb, tmp = temperature_cum_month12)]
  addc <- function(spec, r, what = "change", iqv = iq) chg[[length(chg) + 1]] <<- cbind(outcome = yy, change = CH$v[k], spec = spec, term = what, per10(r, iqv, bin))
  mb <- fitg(dd, yy, "xc + xbase")
  addc("Change + baseline (Model 2)", row_m(mb, "xc", bin)); addc("Change + baseline (Model 2)", row_m(mb, "xbase", bin), "baseline", iqb)

  addc("Change + baseline (Model 0)", row_m(fitg(dd, yy, "xc + xbase", COV0, FIX0), "xc", bin))
  addc("Change + baseline (Model 1)", row_m(fitg(dd, yy, "xc + xbase", COV1, FIX1), "xc", bin))
  addc("Change + baseline (Model 3)", row_m(fitg(dd[complete3 == TRUE], yy, "xc + xbase", COV3), "xc", bin))

  qs <- quantile(dd[[CH$v[k]]], 0:4 / 4); dd[, xq := relevel(cut(get(CH$v[k]), qs, include.lowest = TRUE, labels = paste0("Q", 1:4)), "Q1")]
  mq <- fitg(dd, yy, "xq + xbase")
  chgq[[length(chgq) + 1]] <- cbind(outcome = yy, change = CH$v[k], cuts = paste(round(qs[2:4], 1), collapse = " / "),
      rbindlist(lapply(c("Q2", "Q3", "Q4"), function(q) cbind(contrast = q, row_m(mq, paste0("xq", q), TRUE), n_q = sum(dd$xq == q), events_q = sum(dd[xq == q][[yy]])))))

}
chg <- rbindlist(chg, fill = TRUE)

chg[term == "change", q_fdr := p.adjust(p,"BH"), by = spec]
fwrite(chg, file.path(MO, "change_annual.csv"), bom = TRUE)
fwrite(rbindlist(chgq), file.path(MO, "change_annual_quartiles.csv"), bom = TRUE)

fwrite(d[, c("site_name","date","age","female","edu","income","urban","region","season","phq_ge5","gad_ge5",
 "phq9_score_0_27","gad7_score_0_21","mmse_cov","psqi_cov","pm25_y0","pm25_y1","pm25_y2","pm25_chg1","pm25_chg2",
 as.vector(outer(c(POLL,"temperature"),WIN$w,xcol))), with=FALSE], file.path(MO,"descriptive.csv"))
geo <- fread(file.path(MO,"sites.csv"))
sm <- d[, c(list(n=.N,first=min(date),last=max(date),n_days=uniqueN(date)),lapply(.SD,mean)), by=.(site_name,region),
 .SDcols=c("pm25_y0","pm25_y1","pm25_y2","pm25_chg1","pm25_chg2")]
sm <- merge(sm,geo,by="site_name")
fwrite(sm, file.path(MO, "site_summary.csv"), bom = TRUE)
pmy <- pmm[, .(pm25 = mean(pm), months = .N), by = .(site_name, year = as.integer(substr(year_month, 1, 4)))]
fwrite(merge(pmy, sm[, .(site_name, n, region)], by = "site_name"), file.path(MO, "pm25_site_year.csv"), bom = TRUE)
