# Pelland package inspection

**Handoff decision.** The local package supports evaluation of the published methodology and cross-checking numerical results against exported tables. Full regeneration from the original inputs is blocked by missing source data. Equivalence of the serialized intermediate datasets to the published analysis inputs is unverified. This inspection involved no model fitting, downloaded script execution, R object loading or changes to M3 gates.

## Publication

Joshua C. Pelland and colleagues, *The Resistance Training Dose Response: Meta-Regressions Exploring the Effects of Weekly Volume and Frequency on Muscle Hypertrophy and Strength Gains*, Sports Medicine, DOI 10.1007/s40279-025-02344-w. The local PDF is a publisher-typeset systematic review, accepted 14 October 2025, with a 2025 copyright notice. Its filename uses 2026. The title page gives no revision number. No separate preprint or version history was found.

## Antigravity reading order and M3 evidence

Each basename below resolves to one exact path in the inventory.

1. **M03 classification.** Start with `Pelland_2026_Resistance_Training_Dose_Response.pdf`, methods on PDF pp. 3–4. For hypertrophy a set is direct when the measured muscle is likely the primary force generator and indirect when it is a meaningfully trained synergist. For strength the reference is the tested movement. Training that movement is direct, and another movement meaningfully training the involved musculature can be indirect. Classification therefore depends on the outcome being measured.
2. **M03 weighting.** In `Extracted Data.xlsx` compare `sets.week.direct`, `sets.week.fractional`, `sets.week.all` and the corresponding `frequency.direct`, `frequency.fractional`, `frequency.all`. The paper counts direct work at 1. Indirect work contributes 0, 0.5 or 1 in direct, fractional or total counting, respectively. The frequency example applies these conventions to weekly exposure occasions. `frequency.indirect.set.analysis.pdf` and `sets.week.indirect.set.analysis.pdf` plot AIC/BIC model performance over candidate indirect weights. The workbook provides outcome-specific aggregate exposures. No exercise-by-muscle assignment ledger is supplied to validate individual ShaktiKram exercise mappings.
3. **M3-013 / M16 volume.** Read `1.Setup.R`, `0.Functions.R`, `5.Sets.Week.Fractional.R` and `Arm.Model.Comparison.R` alongside `hypertrophy.sets.week.fractional.table.png`, `strength.sets.week.fractional.table.png` and their sibling plot PDFs. The arm models use `yi` with sampling SE `se`, square-root(sets + 1) for hypertrophy and reciprocal(sets + 1) for strength. Both adjust for fractional frequency, `weeks` and `train.status`, with nested intercepts for `number`, `group` and `observation`. The volume script also specifies contrast-based and two-stage models. `6.Sets.Week.Direct.R`, `7.Sets.Week.Total.R` and `Method.Model.Comparisons.R` cover alternative counting methods and comparisons.
4. **Frequency and moderators.** `2.Frequency.Fractional.R` uses reciprocal(frequency + 1) with fractional weekly sets, duration and training status for both arm models. Scripts 3 and 4 cover direct and total frequency. The 12 primary plot/table pairs span two outcomes, two predictors and three counting methods. `Moderator Analyses` contains weekly-volume interactions, `Secondary Meta-Analysis` contains secondary results and `Funnel Plots` complements the two publication-bias scripts. Study quality is in `TestEx.xlsx`. The PICOS and muscle-size timeline PDFs document eligibility and assessment timing.
5. **Uncertainty and efficiency.** Compare article Tables 3 and 4 with `SDES.Analysis.Plot.pdf`, `Control.Group.Steele.2023.R`, `Pairwise.Comparision.Tables.R` and the four comparison tables below. The primary fractional hypertrophy volume PNG distinguishes percent change, 95% credible bounds and 95% prediction bounds. Its zero-volume row gives 0 for the estimate and credible bounds and NA for prediction bounds. The pairwise credible bounds instead describe differences between modeled doses.

### Explicit published efficiency tiers

Units are fractional sets per week. The minimum is where the estimated marginal mean exceeds the authors' smallest detectable effect size (SDES). The efficiency tiers reflect how many additional sets are required for a further increase exceeding that SDES. These are published group-level descriptions. Open bounds reproduce the paper's uncertainty.

| Outcome and source | SDES | Minimum effective dose | Higher | Intermediate | Lower | Lowest | Unclear |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Hypertrophy, Table 3, PDF p. 14 | 2.05% | 4 | 5–10 | 11–18 | 19–29 | 30–42 | 43+ |
| Strength, Table 4, PDF p. 15 | 3.96% | 1 | 2 | 3–4 | 5–? | — | — |

### Pairwise numerical artifacts

The four .doc files contain HTML tables with seven columns and no empty data cells. `High` and `Low` are the modeled doses (fractional weekly sets or frequency). `Estimate`, `Lower.95.CrI` and `Upper.95.CrI` give the contrast on the exponentiated percent-change scale. `p.null` and `p.sdes` are posterior percentages exceeding zero and the outcome-specific SDES. The examples transcribe the first contrast in each export.

| File | Data rows | High / Low | Estimate / lower / upper | p.null / p.sdes (%) | Final High / Low |
| --- | --- | --- | --- | --- | --- |
| pairwise.comparisons.frequency.fractional.hyp.doc | 21 | 1 / 0 | 1.61 / -0.68 / 4.20 | 91.29 / 34.63 | 6 / 5 |
| pairwise.comparisons.frequency.fractional.str.doc | 21 | 1 / 0 | 12.72 / 10.57 / 15.05 | 100 / 100.00 | 6 / 5 |
| pairwise.comparisons.sets.week.fractional.hyp.doc | 1035 | 1 / 0 | 0.74 / 0.44 / 1.01 | 100 / 0.00 | 45 / 44 |
| pairwise.comparisons.sets.week.fractional.str.doc | 528 | 1 / 0 | 7.59 / 5.73 / 9.40 | 100 / 99.99 | 32 / 31 |

The strength frequency export carries a hypertrophy caption. Its generating script writes `freq.str` to the `.str.doc` file using that caption.

## Workbook schemas

**Extracted Data.xlsx** has one sheet, **Data**, with 711 populated rows including the header and 95 columns. The 710 arm/measurement records comprise 490 strength and 220 hypertrophy rows. The 67 distinct first-author/year pairs correspond to 70 `number` IDs. Longo 2022, Barcelos 2015 and Braith 1989 each have two IDs. The combination of `number`, `group`, `observation` and `measure` distinguishes all 710 rows. The paper reports 67 studies and 2,058 participants. Arm sample sizes recur across measurements.

`group_label` describes the arm. `outcome` and `measure` identify the endpoint, e.g. Bench Press 1RM or Vastus Lateralis MT. Raw pre/post/change means, SDs and SEs follow the source measurement scale. A common raw-outcome unit column is absent. `CL` gives a confidence level in percent. `n` is arm sample size. `weeks` is intervention duration, `sessions.per.week` is overall training schedule, `frequency.*` is weekly target exposure and `sets.week.*` and `reps.week.*` give sets and repetitions per week. `interset.rest.min.*` uses minutes, `hypertrophy.measure.hours` uses hours, `years.exp` uses years and `sex.male` is a percentage. `train.status` is trained/untrained (360/350 rows), with `train.decription` (source spelling) and habitual training fields for context. No separate dictionary establishes units or coding conventions for every column.

**TestEx.xlsx** has one sheet, **TestEx**, with 16 populated rows including the header and 70 columns. The worksheet extends to row 995 with empty trailing rows. Three rubric columns precede 67 author/year study columns. Rows include two section headings, 12 criteria and a total out of 15. Blanks on heading rows are structural.

The following counts exclude the header and empty trailing rows. Blank includes absent cells and empty or whitespace-only strings. Explicit “Not Reported” entries are counted separately. Zero is retained as a value. Neither sheet contains formula or Excel error cells.

### Extracted Data.xlsx / Data

| Position | Source column | Blank | Not Reported |
| --- | --- | --- | --- |
| 1 | number | 0 | 0 |
| 2 | first.author | 0 | 0 |
| 3 | year | 0 | 0 |
| 4 | study.volume.frequency.both | 0 | 0 |
| 5 | design | 0 | 0 |
| 6 | within.unilateral.or.crossover | 660 | 0 |
| 7 | group | 0 | 0 |
| 8 | group_label | 0 | 0 |
| 9 | outcome | 0 | 0 |
| 10 | observation | 0 | 0 |
| 11 | measure | 0 | 0 |
| 12 | hypertrophy.measure.hours | 490 | 67 |
| 13 | hyp.whole.or.fiber | 490 | 0 |
| 14 | str.one.rm | 460 | 0 |
| 15 | test.multi.joint.vs.single.joint | 220 | 0 |
| 16 | isometric_isokinetic_isotonic | 216 | 0 |
| 17 | upper.lower | 0 | 0 |
| 18 | age | 0 | 0 |
| 19 | sex.male | 8 | 0 |
| 20 | body.mass | 17 | 0 |
| 21 | bmi | 45 | 0 |
| 22 | train.status | 0 | 0 |
| 23 | train.decription | 163 | 0 |
| 24 | years.exp | 376 | 0 |
| 25 | habitual.sessions.per.week | 442 | 0 |
| 26 | habitual.frequency.all | 637 | 0 |
| 27 | habitual.sets.per.week.all | 628 | 0 |
| 28 | nutrition.controlled.surplus? | 0 | 0 |
| 29 | nutrition.controlled.surplus.description | 694 | 0 |
| 30 | nutrition.controlled.deficit? | 0 | 0 |
| 31 | nutrition.controlled.deficit.description | 706 | 0 |
| 32 | nutrition.intervention.other? | 0 | 0 |
| 33 | nutrition.intervention.description | 373 | 0 |
| 34 | formal.cardio.intervention? | 0 | 0 |
| 35 | cardio.description | 650 | 0 |
| 36 | formal.sport.training? | 0 | 0 |
| 37 | sport.description | 684 | 0 |
| 38 | other.training? | 0 | 0 |
| 39 | other.training.description | 638 | 0 |
| 40 | load.equated? | 0 | 0 |
| 41 | weeks | 0 | 0 |
| 42 | sessions.per.week | 0 | 0 |
| 43 | no.unique.exercises | 3 | 0 |
| 44 | hyp.number.contributing.exercises | 490 | 0 |
| 45 | frequency.all | 0 | 0 |
| 46 | frequency.direct | 0 | 0 |
| 47 | frequency.fractional | 0 | 0 |
| 48 | sets.week.all | 0 | 0 |
| 49 | sets.week.direct | 0 | 0 |
| 50 | sets.week.fractional | 0 | 0 |
| 51 | rep.range.all | 0 | 0 |
| 52 | rep.range.direct | 185 | 0 |
| 53 | rep.range.fractional | 0 | 0 |
| 54 | reps.week.all | 0 | 0 |
| 55 | reps.week.direct | 0 | 0 |
| 56 | reps.week.fractional | 0 | 0 |
| 57 | sets.week.85%.plus.or.6.reps.or.below.all | 0 | 0 |
| 58 | sets.week.85%.plus.or.6.reps.or.below.direct | 0 | 0 |
| 59 | sets.week.85%.plus.or.6.reps.or.below.fractional | 0 | 0 |
| 60 | load.all | 519 | 0 |
| 61 | load.direct | 557 | 0 |
| 62 | load.fractional | 519 | 0 |
| 63 | failure.nonfailure.mixed.all | 21 | 0 |
| 64 | failure.nonfailure.mixed.direct | 192 | 0 |
| 65 | failure.nonfailure.mixed.fractional | 21 | 0 |
| 66 | percentage.failure.all | 48 | 0 |
| 67 | percentage.failure.direct | 216 | 0 |
| 68 | percentage.failure.fractional | 48 | 0 |
| 69 | failure.definition | 182 | 0 |
| 70 | interset.rest.min.all | 138 | 0 |
| 71 | interset.rest.min.direct | 228 | 0 |
| 72 | interset.rest.min.fractional | 138 | 0 |
| 73 | cat.interset.rest.min.all | 100 | 0 |
| 74 | cat.interset.rest.min.direct | 218 | 0 |
| 75 | cat.interset.rest.min.fractional | 100 | 0 |
| 76 | percentage.multi.joint.vs.single.joint.all | 0 | 0 |
| 77 | percentage.multi.joint.vs.single.joint.direct | 181 | 0 |
| 78 | percentage.multi.joint.vs.single.joint.fractional | 0 | 0 |
| 79 | progression | 118 | 0 |
| 80 | n | 0 | 0 |
| 81 | pre.mean | 0 | 0 |
| 82 | post.mean | 0 | 0 |
| 83 | delta.mean | 479 | 0 |
| 84 | pre.sd | 70 | 0 |
| 85 | pre.se | 611 | 0 |
| 86 | post.sd | 74 | 0 |
| 87 | post.se | 633 | 0 |
| 88 | delta.sd | 555 | 0 |
| 89 | delta.se | 672 | 0 |
| 90 | CL | 566 | 0 |
| 91 | delta.ci.lower | 628 | 0 |
| 92 | delta.ci.upper | 628 | 0 |
| 93 | delta.t.value | 684 | 0 |
| 94 | delta.p.value | 626 | 0 |
| 95 | pre.post.correlation | 700 | 0 |

### TestEx.xlsx / TestEx

| Position | Source column | Blank | Not Reported |
| --- | --- | --- | --- |
| 1 | Criterion | 0 | 0 |
| 2 | Explanation | 3 | 0 |
| 3 | Scoring | 3 | 0 |
| 4 | Amirthalingam2016 | 2 | 0 |
| 5 | Longo2022 | 2 | 0 |
| 6 | Tavares2017 | 2 | 0 |
| 7 | Starkey1996 | 2 | 0 |
| 8 | Steele2015 | 2 | 0 |
| 9 | Ronnestad2007 | 2 | 0 |
| 10 | Marshall2011 | 2 | 0 |
| 11 | Evangelista2021 | 2 | 0 |
| 12 | Kelly2007 | 2 | 0 |
| 13 | Shigaki2017 | 2 | 0 |
| 14 | Neves2022 | 2 | 0 |
| 15 | Correa2022 | 2 | 0 |
| 16 | Zaroni2019 | 2 | 0 |
| 17 | Candow2007 | 2 | 0 |
| 18 | Colquhoun2018 | 2 | 0 |
| 19 | Gentil2018 | 2 | 0 |
| 20 | Schoenfeld2019 | 2 | 0 |
| 21 | Gomes2019 | 2 | 0 |
| 22 | Franco2021 | 2 | 0 |
| 23 | Kumar2023 | 2 | 0 |
| 24 | Arazi2021 | 2 | 0 |
| 25 | Brigatto2022 | 2 | 0 |
| 26 | Ronnestad2011 | 2 | 0 |
| 27 | Hamarsland2022 | 2 | 0 |
| 28 | Radaelli2015 | 2 | 0 |
| 29 | Paulsen2003 | 2 | 0 |
| 30 | Hackett2018 | 2 | 0 |
| 31 | Lasevicius2019 | 2 | 0 |
| 32 | Brigatto2019 | 2 | 0 |
| 33 | Johnsen2021 | 2 | 0 |
| 34 | Schoenfeld2015 | 2 | 0 |
| 35 | Fortes2018 | 2 | 0 |
| 36 | Gentil2015 | 2 | 0 |
| 37 | Carroll1998 | 2 | 0 |
| 38 | Heaselgrave2019 | 2 | 0 |
| 39 | Thomas2016 | 2 | 0 |
| 40 | Barcelos2018 | 2 | 0 |
| 41 | Saric2019 | 2 | 0 |
| 42 | Hass2000 | 2 | 0 |
| 43 | Aube2022 | 2 | 0 |
| 44 | Yue2018 | 2 | 0 |
| 45 | Naclerio2013 | 2 | 0 |
| 46 | Rhea2002 | 2 | 0 |
| 47 | Sooneste2013 | 2 | 0 |
| 48 | McBride2003 | 2 | 0 |
| 49 | Baker2013 | 2 | 0 |
| 50 | Bottaro2011 | 2 | 0 |
| 51 | Serra2018 | 2 | 0 |
| 52 | McLester2000 | 2 | 0 |
| 53 | Mitchell2012 | 2 | 0 |
| 54 | Ostrowski1997 | 2 | 0 |
| 55 | Arazi2011 | 2 | 0 |
| 56 | Ochi2018 | 2 | 0 |
| 57 | Humburg2007 | 2 | 0 |
| 58 | Schlumberger2001 | 2 | 0 |
| 59 | Barcelos2015 | 2 | 0 |
| 60 | Roth2023 | 2 | 0 |
| 61 | Rebai2013 | 2 | 0 |
| 62 | Martin-Hernandez2013 | 2 | 0 |
| 63 | Braith1989 | 2 | 0 |
| 64 | DeMichele1997 | 2 | 0 |
| 65 | Hammarström2020 | 2 | 0 |
| 66 | Enes2023 | 2 | 0 |
| 67 | Van Vossel2023 | 2 | 0 |
| 68 | Kennedy2023 | 2 | 0 |
| 69 | Pedersen2024 | 2 | 0 |
| 70 | Bickel2011 | 2 | 0 |

## Reproducibility, integrity and local rights

- **Source workbook gap.** `1.Setup.R` reads sheets 1 and 2 of `Final.Volume.Data.xlsx`. Only the single-sheet `Extracted Data.xlsx` is supplied. The missing wide input is referenced through fields such as `sets.week.fractional.2` and comparison-direction flags. No verified recipe for reconstructing the original second sheet was located.
- **Calibration gap.** `Control.Group.Steele.2023.R` expects `Polito et al. RT Extracted Data.csv`. That CSV and the derived `Steele.Control.Estimates.RData` needed for the pairwise script are absent. The printed SDES and control plot support a comparison with reported results.
- **Intermediate data and fits.** The four RData files passed gzip integrity checks and carry RDX3/XDR workspace headers. Scripts identify them as arm-level and wide hypertrophy/strength datasets. Internal contents and object safety remain unverified. Fitted arm, contrast and two-stage models and posterior draws are absent. For example, the pairwise script requires four fractional arm model workspaces.
- **Execution context.** `0.Functions.R` contains helper definitions and saves `function.list.RData` and helper files. `1.Setup.R` saves `THEME.RData`. These generated dependencies are absent. Consumers use bare filenames despite the nested package structure. No run-order README, package-version lockfile, standalone data dictionary or upstream checksum manifest was found.
- **Local rights.** The paper states © The Author(s), under exclusive licence to Springer Nature Switzerland AG 2025. It describes data and code availability on OSF. No local reuse licence for the workbooks, scripts, figures or tables was identified. Reuse and redistribution permission is **unverified**. No remote source was consulted.

All 73 downloaded files were readable, nonempty and byte-distinct by SHA-256. PDF page contents opened, PNG and XLSX container checks passed, HTML tables parsed and R sources decoded. No corruption surfaced in these checks. Upstream authenticity and numerical correctness were not independently verified.

## Directory inventory

Package root `.` plus 20 directories. All paths are relative to the package root.

- `Data + Code + Analysis Materials`
- `Data + Code + Analysis Materials/R Scripts`
- `Data + Code + Analysis Materials/R Scripts/Data Files`
- `Funnel Plots`
- `Moderator Analyses`
- `Primary Meta-Regressions`
- `Primary Meta-Regressions/Frequency`
- `Primary Meta-Regressions/Frequency/Hypertrophy`
- `Primary Meta-Regressions/Frequency/Strength`
- `Primary Meta-Regressions/Weekly Volume`
- `Primary Meta-Regressions/Weekly Volume/Hypertrophy`
- `Primary Meta-Regressions/Weekly Volume/Strength`
- `Primary Meta-Regressions -- Pairwise Comparison Tables`
- `Secondary Meta-Analysis`
- `Secondary Meta-Analysis/Frequency`
- `Secondary Meta-Analysis/Frequency/Hypertrophy`
- `Secondary Meta-Analysis/Frequency/Strength`
- `Secondary Meta-Analysis/Weekly Volume`
- `Secondary Meta-Analysis/Weekly Volume/Hypertrophy`
- `Secondary Meta-Analysis/Weekly Volume/Strength`

## Downloaded file inventory

Sizes are bytes. The two inspection outputs are excluded.

| Path | Format | Category | Bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| `Data + Code + Analysis Materials/Extracted Data.xlsx` | XLSX | extracted research dataset | 263393 | `8237b09419783ca45261d2517ba4c87fba486882413a3230d49a59f2e267d73a` |
| `Data + Code + Analysis Materials/frequency.indirect.set.analysis.pdf` | PDF | supplementary figure | 7715 | `1c9b3473f9191afb6c4f63c43d8101a411fb1c01463a737cee087764e8171c64` |
| `Data + Code + Analysis Materials/Inclusion and Exclusion Criteria (PICOS FRAMEWORK).pdf` | PDF | eligibility methodology | 48081 | `2b2bff9230f0d42c35f1b1d20403400aa731328a4d9172d1800f2f7127994e0a` |
| `Data + Code + Analysis Materials/Muscle Size Timelines Figure.pdf` | PDF | supplementary figure | 56116 | `4d106aebc41ffb097be67c9406f3ec44ac05494f228bd65f7281220b0231b25f` |
| `Data + Code + Analysis Materials/R Scripts/0.Functions.R` | R source | analysis script | 129217 | `9535fa4984d4b6a6be74cf48f901fe366d22ab59753c00f5f761662c92bf32e8` |
| `Data + Code + Analysis Materials/R Scripts/1.Setup.R` | R source | analysis script | 17529 | `b5f659358a523f7c6b6aba198b402aee409425aa0e76141762c35153c61f2099` |
| `Data + Code + Analysis Materials/R Scripts/2.Frequency.Fractional.R` | R source | analysis script | 11787 | `46fb6b90f6e2155be4ebbe3adc19971dad26afe97cc78bea802abe391087e248` |
| `Data + Code + Analysis Materials/R Scripts/3.Frequency.Direct.R` | R source | analysis script | 11561 | `4c0decc90d2d55a0820a0a939c913298594f12e069520d35e5f285c4640939df` |
| `Data + Code + Analysis Materials/R Scripts/4.Frequency.Total.R` | R source | analysis script | 11408 | `fe548ea81cfc065bb5a20a9886b151a84c33fd8533650bd05247bf998651a521` |
| `Data + Code + Analysis Materials/R Scripts/5.Sets.Week.Fractional.R` | R source | analysis script | 14458 | `c42fe73e0554bad219300a697aff4081a864340e0084724b81be5ff302974aab` |
| `Data + Code + Analysis Materials/R Scripts/6.Sets.Week.Direct.R` | R source | analysis script | 11543 | `8c2ff82dd7fefdf31719c5f3df9d65a07e404f0103b2f002fa1bfec97de1cff6` |
| `Data + Code + Analysis Materials/R Scripts/7.Sets.Week.Total.R` | R source | analysis script | 11405 | `2bed0f6667f1e5685125c5f1e14818222611545b262d0d17f9fc84da8ea72087` |
| `Data + Code + Analysis Materials/R Scripts/Arm.Model.Comparison.R` | R source | analysis script | 57887 | `a21ffc0172ad7d304a369394aecc7abef5b83995507280df8616361b0b0550a6` |
| `Data + Code + Analysis Materials/R Scripts/Control.Group.Steele.2023.R` | R source | analysis script | 11736 | `08a8931a6d8a92f1d5c892018f8f530bc49af8e62ca5dbffe648dddbdf7e9a73` |
| `Data + Code + Analysis Materials/R Scripts/Data Files/data.hyp.RData` | gzip / R workspace v3 (XDR) | serialized analysis data | 98507 | `ebfee324457644cde7f90297022afafff37ef50c8d52c1cb847a13204d9f064b` |
| `Data + Code + Analysis Materials/R Scripts/Data Files/data.str.RData` | gzip / R workspace v3 (XDR) | serialized analysis data | 153394 | `76a1e9d4c153452449242d6dbb4640c16d54fbe2e6f595a87a7699627a3981ba` |
| `Data + Code + Analysis Materials/R Scripts/Data Files/data.wide.hyp.RData` | gzip / R workspace v3 (XDR) | serialized analysis data | 98729 | `ee2988498e316ec8dfbdb4feb69a6cd9509203cef7692903caa20d458e636821` |
| `Data + Code + Analysis Materials/R Scripts/Data Files/data.wide.str.RData` | gzip / R workspace v3 (XDR) | serialized analysis data | 163427 | `e088c929e85fff399b9cdd7fcef039d8a7c85f8b87bd88dd0db0012cdc0a69b6` |
| `Data + Code + Analysis Materials/R Scripts/Method.Model.Comparisons.R` | R source | analysis script | 14914 | `49f900270583151593288958dab1a6b8b0a0c78f2f8f5e3057f45b297bd173b4` |
| `Data + Code + Analysis Materials/R Scripts/Pub.Bias.Check.Frequency.R` | R source | analysis script | 26212 | `3ced97b08410c93b4cf26c8c4b1c93b52fe7697f47a867099d079ee2eddb9718` |
| `Data + Code + Analysis Materials/R Scripts/Pub.Bias.Check.Weekly.Volume.R` | R source | analysis script | 26253 | `8095b06849c32793d35e0b4b5e6750190b54af5f1aa9eeb947eef16775c42295` |
| `Data + Code + Analysis Materials/SDES.Analysis.Plot.pdf` | PDF | supplementary figure | 74394 | `7b8e66e87427802bae85f3c64938340012b926ae80340db77de34bdd17ec388a` |
| `Data + Code + Analysis Materials/sets.week.indirect.set.analysis.pdf` | PDF | supplementary figure | 7890 | `ff6b1e8392e594293c24cf5aaee0385e446fd3b9e10459817394d63d1a24db99` |
| `Data + Code + Analysis Materials/TestEx.xlsx` | XLSX | study quality assessment | 154159 | `cad8eb49f9025350cb73a22acc2a4f6a03be8aed9af30635392f371889637047` |
| `Funnel Plots/hypertrophy.frequency.pub.bias.plot.pdf` | PDF | Funnel Plots plot | 35616 | `802127928acab7ac1b4c735853cc9b980ac72005333c38233401984295205705` |
| `Funnel Plots/hypertrophy.sets.week.pub.bias.plot.pdf` | PDF | Funnel Plots plot | 39595 | `09f77e98b74e3e6c6bd7648fddce23bd076a8b37fb07ca72e049e6e394049e25` |
| `Funnel Plots/strength.frequency.pub.bias.plot.pdf` | PDF | Funnel Plots plot | 66090 | `af963bba4ee66624e44998159f7601a03c4702fab23be80c47064433fedd34cf` |
| `Funnel Plots/strength.sets.week.pub.bias.plot.pdf` | PDF | Funnel Plots plot | 71857 | `99945773219ee644e00b7db3dd8e8fedc793fa002de262cfac411a3b2a97b2f3` |
| `Moderator Analyses/hypertrophy.sets.week.fractional.interaction.plots.pdf` | PDF | Moderator Analyses plot | 176654 | `d8a0888650b01068a6c6b743f281482a767dcca54969b0af92f3e1b70fab0a9f` |
| `Moderator Analyses/interaction.plots.variables.pdf` | PDF | Moderator Analyses plot | 44417 | `4197a6ae80f017046118911b95a07eb861bf7c83b5665458b46b46e52d523789` |
| `Moderator Analyses/strength.sets.week.fractional.interaction.plots.pdf` | PDF | Moderator Analyses plot | 140439 | `f8baa115726dae3573c69eab62e85aaba1d7018bf716fba5618a4eb0e063676d` |
| `Pelland_2026_Resistance_Training_Dose_Response.pdf` | PDF | published article | 2610940 | `c70f2414145436f558a466a9914d06868118359acea6b3df7292a2436992c74f` |
| `Primary Meta-Regressions/Frequency/Hypertrophy/hypertrophy.frequency.direct.plot.pdf` | PDF | Primary Meta-Regressions plot | 24106 | `c449bc297aa2c5a9c5af43e1b8c213f83c51ab3d04871d52e0b0f64e3daa9247` |
| `Primary Meta-Regressions/Frequency/Hypertrophy/hypertrophy.frequency.direct.table.png` | PNG | primary numerical table | 112265 | `bad2120571b257aed161d986f80e0fc9e5c8eababd783ab2e70fff04dbd92547` |
| `Primary Meta-Regressions/Frequency/Hypertrophy/Hypertrophy.frequency.fractional.plot.pdf` | PDF | Primary Meta-Regressions plot | 24178 | `83f33b6bbb5ade9b86fb3b28ec54bfbbc969edacfeb2cded6884a195be62a8f7` |
| `Primary Meta-Regressions/Frequency/Hypertrophy/hypertrophy.frequency.fractional.table.png` | PNG | primary numerical table | 109419 | `49af3499795e59eae0e0af9ccd798ce7e7975b588e225d4839664054eb2468ce` |
| `Primary Meta-Regressions/Frequency/Hypertrophy/Hypertrophy.frequency.total.plot.pdf` | PDF | Primary Meta-Regressions plot | 23834 | `e4c74d23d51ac897d7307246154ac1bf0bf92cf719d425a963ba564f37e5995f` |
| `Primary Meta-Regressions/Frequency/Hypertrophy/hypertrophy.frequency.total.table.png` | PNG | primary numerical table | 112542 | `1e86e8060a6175a3858fc10030eabb6ea09c55823e20923a1346dc03985929cc` |
| `Primary Meta-Regressions/Frequency/Strength/strength.frequency.direct.plot.pdf` | PDF | Primary Meta-Regressions plot | 38434 | `96f601eae2aeff232c9b4d649dd5a3674f565c8b63d84ef8d93de6dc6de7570a` |
| `Primary Meta-Regressions/Frequency/Strength/strength.frequency.direct.table.png` | PNG | primary numerical table | 117542 | `138b5e5b86d850933d8a4c3e6c68c07348713a57648fca3b379e410ba583c752` |
| `Primary Meta-Regressions/Frequency/Strength/Strength.frequency.fractional.plot.pdf` | PDF | Primary Meta-Regressions plot | 38672 | `a2dfcb6f8b903b3f8e3fadb1ccc8ccff71d95a85c4d5ddce66ffdc27e53bb012` |
| `Primary Meta-Regressions/Frequency/Strength/strength.frequency.fractional.table.png` | PNG | primary numerical table | 114419 | `a5314e18c39c32751808360a1f0693299b0e24ea3cc99bae0b1c4113b0052fc5` |
| `Primary Meta-Regressions/Frequency/Strength/Strength.frequency.total.plot.pdf` | PDF | Primary Meta-Regressions plot | 38559 | `abee93c9fcb1bc35635d1730385c30ee856819fa4daa164ef7be0c69c98cca8c` |
| `Primary Meta-Regressions/Frequency/Strength/strength.frequency.total.table.png` | PNG | primary numerical table | 110532 | `aa4db8c42f65fcb7ee5f463496f8216d122d1ce3a2930a08b5477751e4a08aee` |
| `Primary Meta-Regressions/Weekly Volume/Hypertrophy/hypertrophy.sets.week.direct.plot.pdf` | PDF | Primary Meta-Regressions plot | 27912 | `a5a00d40da0a826a4847f5c3665158de49d1e46f1d29133bab0980749a1ff79a` |
| `Primary Meta-Regressions/Weekly Volume/Hypertrophy/hypertrophy.sets.week.direct.table.png` | PNG | primary numerical table | 470552 | `39d2ed70d936186ac3c59f0755663ef1c492cc80837aa97575e67e46e7fe9e80` |
| `Primary Meta-Regressions/Weekly Volume/Hypertrophy/hypertrophy.sets.week.fractional.plot.pdf` | PDF | Primary Meta-Regressions plot | 27897 | `798853ffdfbce875413d827101fb27e62219f3d03081ac8a255f5336aa749aa1` |
| `Primary Meta-Regressions/Weekly Volume/Hypertrophy/hypertrophy.sets.week.fractional.table.png` | PNG | primary numerical table | 471771 | `57dd91b1b728070c2d50354587e44a6ed21d53dcd6125cdbfeaad830873ce139` |
| `Primary Meta-Regressions/Weekly Volume/Hypertrophy/hypertrophy.sets.week.total.plot.pdf` | PDF | Primary Meta-Regressions plot | 28318 | `d8f5ba1543bc57a6bbff76db102be8a0224d93c5d04da668f2af635c5ff474d2` |
| `Primary Meta-Regressions/Weekly Volume/Hypertrophy/hypertrophy.sets.week.total.table.png` | PNG | primary numerical table | 510870 | `f50403af2583f4587f283ef3aec172010a1e230727b5c9c7679f1f25acd4a8b4` |
| `Primary Meta-Regressions/Weekly Volume/Strength/strength.sets.week.direct.plot.pdf` | PDF | Primary Meta-Regressions plot | 39134 | `fcbb0b1756639eceee8228dcccfa2f2660c41d907ad98cc7a7a2f3a0f00cacd2` |
| `Primary Meta-Regressions/Weekly Volume/Strength/strength.sets.week.direct.table.png` | PNG | primary numerical table | 213129 | `10ba9c29bad76a9d8bcf81e7640b7a8ed8f4af3dbcc4de90fc2e16ad53780aef` |
| `Primary Meta-Regressions/Weekly Volume/Strength/strength.sets.week.fractional.plot.pdf` | PDF | Primary Meta-Regressions plot | 40926 | `157470f6d00dbed8d973f0dd8b9c4e1637c64bad59b60e5a7d9180ecc9f8be4c` |
| `Primary Meta-Regressions/Weekly Volume/Strength/strength.sets.week.fractional.table.png` | PNG | primary numerical table | 355275 | `8e6d4fdd77c7a3fd8b4ae8507bdc817a61572dd70c9d27079bc0ea154ef60b36` |
| `Primary Meta-Regressions/Weekly Volume/Strength/strength.sets.week.total.plot.pdf` | PDF | Primary Meta-Regressions plot | 42868 | `c8892070183648baad32c59b39c0d38d085411605047489e57db32bde173a41f` |
| `Primary Meta-Regressions/Weekly Volume/Strength/strength.sets.week.total.table.png` | PNG | primary numerical table | 501684 | `d1daca0d5721af03fe5033fc678bd7493076a47ced12693fee02039f07eba1fd` |
| `Primary Meta-Regressions -- Pairwise Comparison Tables/Pairwise.Comparision.Tables.R` | R source | analysis script | 6176 | `5b793fb78c9f38f130b91b96e4c2a258c9960a7cc3898ab0fc83f8417dd04bbd` |
| `Primary Meta-Regressions -- Pairwise Comparison Tables/pairwise.comparisons.frequency.fractional.hyp.doc` | HTML table (.doc) | pairwise numerical table | 15605 | `ddb040103d412e3fded82362c865f1255f583b107cc34687240973994ac5ce55` |
| `Primary Meta-Regressions -- Pairwise Comparison Tables/pairwise.comparisons.frequency.fractional.str.doc` | HTML table (.doc) | pairwise numerical table | 15576 | `1f303a6e201709bc3e4024b9626a0ce2c45a07144d8bd6826ce6dea3acb61d1e` |
| `Primary Meta-Regressions -- Pairwise Comparison Tables/pairwise.comparisons.sets.week.fractional.hyp.doc` | HTML table (.doc) | pairwise numerical table | 698351 | `b7f22145ede04d7f198f251a594f2d15bfccfd774f1dfbb8e2a54aa16e266179` |
| `Primary Meta-Regressions -- Pairwise Comparison Tables/pairwise.comparisons.sets.week.fractional.str.doc` | HTML table (.doc) | pairwise numerical table | 356671 | `43f929ba34123f59e08c55ecbd81239547fc23430259f1449b4f445d378c87fc` |
| `Secondary Meta-Analysis/Frequency/Hypertrophy/hypertrophy.frequency.direct.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 164590 | `32197004b556623e7336911033b2d0e4b1dccd19d38237a1634f0279b1c08a7c` |
| `Secondary Meta-Analysis/Frequency/Hypertrophy/hypertrophy.frequency.fractional.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 170322 | `801f708f622db2107c68a178cdae5c152845000bc69bcca8217a2a6920d6946d` |
| `Secondary Meta-Analysis/Frequency/Hypertrophy/hypertrophy.frequency.total.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 170189 | `f87d500bdb7648fe4916703e82e7a8368ed36df347c834ed8d4d02059bd44956` |
| `Secondary Meta-Analysis/Frequency/Strength/strength.frequency.direct.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 239938 | `5d06c505877e9ef9ca35838e47b03aa06346126367b4cba3f8212f37d971fad9` |
| `Secondary Meta-Analysis/Frequency/Strength/strength.frequency.fractional.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 307695 | `61c975ed3e4847bfc56b464762757c3c94f3e812aff542a2609ab01ee4d780f7` |
| `Secondary Meta-Analysis/Frequency/Strength/strength.frequency.total.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 307553 | `567b05ea1f8da7996ef24a17e4fe92afff476249f717fd065ddd9ab6cb0b7f9e` |
| `Secondary Meta-Analysis/Weekly Volume/Hypertrophy/hypertrophy.sets.week.direct.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 273273 | `b17963b8755273eeb9c4c0e0c5dee556e7960cb90c6d858c902b39b62a77e22d` |
| `Secondary Meta-Analysis/Weekly Volume/Hypertrophy/hypertrophy.sets.week.fractional.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 303394 | `c67e68bd10f402e9826ca0cf4228a53dc5e0564121aba75c77b75faad3564ce6` |
| `Secondary Meta-Analysis/Weekly Volume/Hypertrophy/hypertrophy.sets.week.total.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 303673 | `9380ad7b926c319948a35a3e72779ab0ad3db9e2db7707acf358e92649452bbc` |
| `Secondary Meta-Analysis/Weekly Volume/Strength/strength.sets.week.direct.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 373029 | `34914a9c5c9a141666be78e23f1e7735dfa3b7f5ca716ba89733161809b47b5d` |
| `Secondary Meta-Analysis/Weekly Volume/Strength/strength.sets.week.fractional.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 509752 | `6b7af19564e2143ef74b03f5ada9b72c34dd6039afcf504af78ab33a337ed6e5` |
| `Secondary Meta-Analysis/Weekly Volume/Strength/strength.sets.week.total.secondary.plot.pdf` | PDF | Secondary Meta-Analysis plot | 509139 | `dfa7f1ec051d761d5ddf128b98bcac6ce0fddaa8d0d54b764db311d7149e6bb2` |

