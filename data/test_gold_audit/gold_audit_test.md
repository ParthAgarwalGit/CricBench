# Audit of the Test gold queries

Covers all 169 queries in [`data/full_datasets/test.json`](../full_datasets/test.json), checked against `tests.db`. Each query was read against its English question. Every suspected error was then run next to a corrected query to see whether the answer actually changes. The same list, with the gold SQL and the corrected SQL for each flagged question, is in `gold_audit_test.csv` (one row per question and category, so a question with two problems has two rows).

**Status:** the corrections come from a single audit pass and have not been reviewed by a second person yet. `data/full_datasets/test.json` is unchanged.

## Summary

109 of the 169 questions have at least one problem:

| Problem | Questions | Answer changes when corrected |
|---|---:|---|
| SQL errors | 28 | yes, all that could be corrected |
| Home/away taken from `team1`/`team2` | 8 | yes |
| "after YYYY" includes YYYY | 38 | yes (Q122 and Q160 also have this, but their answer doesn't change) |
| "in YYYY" uses the season, not the calendar year | 12 | yes (Q117 and Q120 also have this, but their answer doesn't change) |
| Contradicts the domain-knowledge (DK) prompt | 9 | yes, mostly small numeric changes |
| Not answerable from this database | 15 | - |
| `LIMIT` cut-off falls inside a tie | 15 | gold row is arbitrary |
| Ambiguous question | 4 | - |

A question can fall under more than one problem, so the rows add up to more than 109.

**Problems that affect several questions at once:**

- **Year boundaries.** 40 of the 41 "after YYYY" questions include YYYY itself (`start_date >= 'YYYY-01-01'`), and the answer changes for 38 of them. Only Q168 starts at YYYY+1, and it is the only one of these the models get right (81%). Of 984 single-shot model answers to these questions, 94% leave YYYY out, which is the normal reading of "after". For "in YYYY", the gold uses `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season; the DK prompt says to use the year of `start_date`.
- **`team1` is not always the home side.** It is the home team in 638 of the 899 matches, team2 in 225, and 36 are at neutral venues. Home/away questions, and series filters such as `team1 = 'England' AND team2 = 'India'`, give wrong answers. Q98 (2018 England-India series) gets Kohli 353 instead of 593.
- **Series names recur.** 108 of the 186 series names appear in more than one season, so "in a single series" queries that group by `series_name` alone merge separate series (Q8, Q13, Q71).
- **Overs start at 0.** `over_number` is 0-based, so the "first ball" queries that use `over_number = 1` look at the second over (Q17, Q44, Q56).
- **The data starts on 19 Dec 2001.** Debut and "first Test" questions treat a player's first match in the database as their debut (Q5, Q19, Q31, Q44, Q84, Q104). The database is also missing some Tests, for example 2 of the 3 in the 2004 India-Pakistan series.
- **Running totals without `ORDER BY`.** `SUM(...) OVER (PARTITION BY ...)` without an `ORDER BY` gives the innings total, not a running total. "When X reached N runs" queries therefore return the first ball of the innings (Q7, Q12, Q63, Q84).
- **Women's Tests.** The database has 22 women's Tests, and most gold queries don't filter by gender (see Q143).

**Minor issues that don't change the answer:**

- **Same answer by coincidence:** Q34 codes "in India" as any Test involving India, Q43 has the running-total bug, and Q60 and Q111 depend on team order.
- **Q95** has no `wicket_type` filter.
- **Bowler-wicket filter:** the gold version excludes only run out, retired hurt and obstructing the field. It still counts the 3 rows of "retired not out" and "handled the ball".

**Strict DMA and extra columns.** DMA requires exactly the gold's columns, and most questions don't say which columns to return. On the Test set, a model answer that contains the gold's rows but adds a column (for example `player_id`) is marked wrong. Allowing extra columns raises the frontier runs' matches from 1,287 to 1,804 of 5,408 answers. This is a metric issue, not a gold error.

## Effect on the frontier-model results

[`gold_dataset_test_audit_corrected.json`](gold_dataset_test_audit_corrected.json) applies this audit (each entry has an `audit` field with its status and problems): the 74 questions with a clear fix are corrected, the 35 that are unanswerable, tied or ambiguous are marked excluded, and the other 60 are unchanged. Scored against it with the published scoring settings, on the 536 instances that remain:

| Run | DMA, released gold (676 instances) | DMA, corrected gold (536 instances) |
|---|---:|---:|
| GPT-6.2 Sol, SO | 21.4 | 45.0 |
| GPT-6.2 Sol, DK | 29.3 | 59.5 |
| GPT-6 Luna, SO | 15.1 | 31.2 |
| GPT-6 Luna, DK | 27.1 | 55.0 |
| Claude Sonnet 5.5, SO | 19.8 | 36.8 |
| Claude Sonnet 5.5, DK | 27.8 | 53.9 |
| GPT-6 Luna agentic, SO | 24.7 | 49.8 |
| GPT-6 Luna agentic, DK | 29.4 | 60.6 |

The full tables are in [`results/final_test_summary.md`](../../results/final_test_summary.md).

Predicted queries that timed out under the scoring load (8 queries in parallel) were executed again with 4 in parallel; two GPT-6.2 Sol answers then finished in time, which moved Sol DK from 59.3 to 59.5.

The paper's earlier models were scored on the same 536 instances. Claude Haiku 4.5, GPT-5.4 Mini and DeepSeek V4-Pro had to be rerun, because their stored Test SQL is cut off at 500 characters; Qwen3-235B keeps its original answers. Corrected-gold DMA, SO / DK: Haiku 4.5 8.2 / 35.8, GPT-5.4 Mini 8.8 / 32.1, DeepSeek V4-Pro 34.3 / 52.4 (all reruns, so not comparable with their published released-gold scores), Qwen3-235B 11.6 / 19.2 (released gold: 4.1 / 7.7).

Every model, including Haiku 4.5, GPT-5.4 Mini, DeepSeek V4-Pro and Qwen3-235B from the paper, scores far lower on flagged questions than on clean ones. Averaged over all 16 runs, DMA is 7.1% on the flagged questions and 38.7% on the 60 clean ones. Test scores on the released gold are therefore depressed by gold errors, not only by model mistakes.

## Effect on the 50%-sample vs other-half gap

The frontier models were first run on a random 50% sample of the questions (not the subset in `data/stratified_datasets/`), then on the rest. The gold errors do not explain why the first half scored higher than the second half:

- **Spread evenly.** The 109 flagged questions are split 54 in the 50% sample and 55 in the other half.
- **Clean questions only.** On the 60 clean questions, every run's half gap (16 runs, including the paper's earlier models) is still within what random half-splits produce: 9% to 100% of splits have a gap at least as large.
- **Corrected gold.** Rescored against corrected gold, the frontier runs' gaps run from -3.2 to +9.4 points. That is also within random-split range (21% to 87%).
- **The agentic pilot looked easy partly because of the gold.** 8 of its 15 questions have sound gold, compared with 52 of the other 154. Its clean questions are also easier than average (49% vs 37% DMA across all runs).

## Flagged questions

## SQL errors (the gold answer is wrong) (28)

| Q | Level | Question | Problem | Gold answer | Corrected answer |
|---:|---|---|---|---|---|
| 5 | Hard | List the players who scored a century in their debut Test match. | Adds up a batter's runs over the whole match, not one innings. 'Debut' is the first match in the database, which starts in Dec 2001, so established players such as Langer and Kallis count as debutants. | MA Agarwal; JL Jonassen; HD Rutherford ... (95 rows) | JL Langer; ML Hayden; JH Kallis ... (58 rows) |
| 7 | Hard | Which player was the non-striker when Brian Lara scored his 400th run? | The running-total window has no `ORDER BY`, so it is the innings total. The query returns the non-striker on the first ball Lara faced, not on his 400th run. | CH Gayle | RD Jacobs |
| 8 | Hard | Find the wicketkeepers who have taken more than 5 stumpings in a single series. | Groups by `series_name` only, but 108 of 186 series names recur across seasons, so separate series are merged (Dhoni '13 stumpings in a series'). | Sarfraz Ahmed, 7; HAPW Jayawardene, 7; MS Dhoni, 13 ... (5 rows) |  |
| 12 | Hard | Who was the bowler when Alastair Cook scored his final Test century? | Running total without `ORDER BY` (as Q7). The 'final century' subquery returns one row per group, so `=` takes an arbitrary one: the answer is a Pakistan bowler, but Cook's final century was against India. | Umar Gul | RA Jadeja |
| 13 | Hard | List the players who have been dismissed 'stumped' more than twice in the same series. | Series names recur across seasons (as Q8). | MJ Clarke, 3 |  |
| 14 | Hard | Identify the match where a team won despite being bowled out for less than 100 runs in their first innings. | Only checks inning 1, so it misses the first innings of the side batting second. | 531630, Dubai International Cricket Stadium; 1152839, Lord's | 514029, Newlands; 531630, Dubai International Cricket Stadium; 1152839, Lord's ... (4 rows) |
| 17 | Hard | List the bowlers who have taken a wicket with the very first ball of a Test match. | `over_number` starts at 0 in this database, so `over_number = 1` is the second over. | Sohail Tanvir; I Sharma; SCJ Broad ... (7 rows) | RJ Sidebottom; Mashrafe Mortaza; DW Steyn ... (7 rows) |
| 19 | Hard | How many times did a player score a century in each of their first two Test matches? | Counts a 'century' over the whole match, not one innings. The first two Tests are the first two in the database (data starts Dec 2001). | 15 | 5 |
| 21 | Medium | Which player has the most Test ducks against Australia? | Groups all balls by `player_out_id`, so `SUM(runs_scored)` is the runs off the dismissal ball, not the innings. Almost every dismissal counts as a duck (Root '68 ducks'). | JE Root, 68 | I Sharma, 11 |
| 22 | Hard | Who was the non-striker during the largest partnership of the 2004 series between India and Pakistan? | Groups the partnership by ordered (striker, non-striker) pair, which splits each partnership in two. 'The non-striker' of a partnership is not well defined. Only 1 of the 3 Tests in that series is in the data. | R Dravid | R Dravid, 131; VVS Laxman, 131 |
| 35 | Medium | How many lbw dismissals were made by Ravichandran Ashwin in home Tests? | 'Home Tests' is coded as any Test involving India. | 116 | 92 |
| 36 | Medium | Which team has the best win percentage at the WACA, Perth? | `LIKE '%Perth%'` takes in Perth Stadium and misses WACA rows named without 'Perth'. | Australia, 87.5 | South Africa, 75.0 |
| 42 | Hard | Which ground has seen the most Test runs scored without a single century? | The century check adds a batter's runs over the whole match. | Lord's, 1967 | Lord's, 3618 |
| 44 | Hard | List the players who have taken a wicket with their very first ball in Test cricket. | Uses `over_number = 1` (the second over) and any over-1 ball of the debut match, not the bowler's first ball. Debut = first match in the database. | NW Bracken; TL Moreki | RMS Eranga; Nazmul Hossain; DL Piedt ... (8 rows) |
| 51 | Medium | How many lbw dismissals were made by James Anderson in home Tests? | `AND`/`OR` precedence: `... AND venue LIKE '%Lord%' OR venue LIKE '%Oval%' OR ...` counts every delivery at those grounds. | 347633 | 59 |
| 54 | Hard | Who was the non-striker when Alastair Cook scored his double century against Australia in 2010? | Takes the non-striker from an arbitrary row of the innings, not the ball on which Cook reached 200. | AJ Strauss | IJL Trott |
| 56 | Hard | List the players who have taken a wicket with their very first ball in a Test innings. | `over_number = 1` is the second over. 'Their very first ball in an innings' more naturally means each bowler's first ball. | AM Blignaut; NW Bracken; M Zondeki ... (34 rows) | SM Pollock; AJ Hall; AJ Bichel ... (140 rows) |
| 58 | Hard | Who was the non-striker when Ricky Ponting was dismissed in his last Test innings? | `LIMIT 1` without `ORDER BY` returns his first-innings dismissal, not his last innings. | MJ Clarke | EJM Cowan |
| 61 | Hard | Identify the match where a team lost despite scoring 500+ runs in their first innings. | Only inning 1 counts as a first innings (as Q14). | 249223, Adelaide Oval; 1019985, Basin Reserve; 1276902, Trent Bridge, Nottingham ... (4 rows) | 225257, Headingley; 225258, Kennington Oval; 249223, Adelaide Oval ... (10 rows) |
| 63 | Hard | Who was the bowler when Michael Clarke scored his triple century against India? | Running total without `ORDER BY` (as Q7). | Z Khan | I Sharma |
| 71 | Hard | List the players who have taken atleast 10 catches in a single series. | Series names recur across seasons (as Q8). | R Dravid, Border-Gavaskar Trophy, 11; Liton Das, Sri Lanka tour of Bangladesh, 19; Adnan Akmal, Pakistan in New Zealand Test Series, 11 ... (321 rows) | Adnan Akmal, Pakistan in New Zealand Test Series, 11; Adnan Akmal, Pakistan v Sri Lanka Test Series, 10; MJ Prior, Bangladesh in England Test Series, 10 ... (219 rows) |
| 81 | Hard | Identify the match where a team won despite scoring less than 200 runs in their first innings in the 2020s. | Only inning 1 counts as a first innings (as Q14). | 1239546, Kennington Oval, London; 1426555, Perth Stadium; 1432209, Kingsmead, Durban ... (8 rows) | 1223869, Adelaide Oval; 1239546, Kennington Oval, London; 1243386, Narendra Modi Stadium ... (19 rows) |
| 82 | Medium | Who has the highest batting average for Australia against India in India (min 5 matches)? | Not restricted to matches in India. 'Min 5 matches' is coded as 5 dismissals. | A Symonds, 68.33 | SPD Smith, 50.31 |
| 94 | Hard | Identify the match where a team won after being bowled out for less than 120 runs in their first innings. | Only inning 1 counts as a first innings (as Q14). | 64102, Wankhede Stadium; 531630, Dubai International Cricket Stadium; 995451, Pallekele International Cricket Stadium ... (4 rows) | 64102, Wankhede Stadium; 514029, Newlands; 531630, Dubai International Cricket Stadium ... (8 rows) |
| 98 | Medium | Identify the batsman who scored the most runs in the 2018 series between England and India. | Requires `team1 = 'England' AND team2 = 'India'`, which misses the 2 Tests stored the other way round. | V Kohli, 353 | V Kohli, 593 |
| 103 | Hard | Identify the match where a team won despite scoring less than 150 runs in their first innings in the 2010s. | Only inning 1 counts as a first innings (as Q14). | 406200, Sydney Cricket Ground; 531630, Dubai International Cricket Stadium; 995451, Pallekele International Cricket Stadium ... (4 rows) | 406200, Sydney Cricket Ground; 514029, Newlands; 531630, Dubai International Cricket Stadium ... (7 rows) |
| 108 | Medium | List all players who have been dismissed 'LBW' by Ravichandran Ashwin in home Tests. | 'Home Tests' is coded as any Test involving India (as Q35). | NM Lyon; EJM Cowan; R Rampaul ... (77 rows) | 64 |
| 158 | Medium | List the top 5 players with most ducks after 2015. | Duck logic as in Q21 (Root '239 ducks'). Also includes 2015. | JE Root, 239; BA Stokes, 195; FDM Karunaratne, 158 ... (5 rows) | JJ Bumrah, 28; K Rabada, 21; SCJ Broad, 20 ... (5 rows) |

## Home/away taken from team1/team2 (8)

| Q | Level | Question | Problem | Gold answer | Corrected answer |
|---:|---|---|---|---|---|
| 45 | Medium | Which team has the most wins against Australia in Australia? | Treats `team1` as the home side, but `team1` is the home team in only 638 of the 899 matches (team2 in 225; 36 are at neutral venues). | South Africa, 7 | India, 6 |
| 57 | Medium | Which team has the most wins against India in India? | Treats `team1` as the home side, but `team1` is the home team in only 638 of the 899 matches (team2 in 225; 36 are at neutral venues). | South Africa, 6 | South Africa, 4 |
| 68 | Medium | Which team has the highest percentage of drawn matches away from home? | Treats `team1` as the home side, but `team1` is the home team in only 638 of the 899 matches (team2 in 225; 36 are at neutral venues). | India, 27.68 | India, 27.5 |
| 74 | Medium | Which team has the highest percentage of away wins in the 21st century? | Treats `team1` as the home side, but `team1` is the home team in only 638 of the 899 matches (team2 in 225; 36 are at neutral venues). | Australia, 50.43 | Australia, 41.67 |
| 87 | Medium | Which team has the highest percentage of home wins in the 21st century? | Treats `team1` as the home side, but `team1` is the home team in only 638 of the 899 matches (team2 in 225; 36 are at neutral venues). | India, 60.71 | Australia, 68.5 |
| 96 | Medium | Which team has the highest percentage of drawn matches at home? | Treats `team1` as the home side, but `team1` is the home team in only 638 of the 899 matches (team2 in 225; 36 are at neutral venues). | Pakistan, 29.41 | Pakistan, 33.33 |
| 109 | Medium | Which team has the highest percentage of draws away from home (min 20 matches)? | Treats `team1` as the home side, but `team1` is the home team in only 638 of the 899 matches (team2 in 225; 36 are at neutral venues). | India, 27.68 | India, 27.5 |
| 147 | Medium | List up to 10 players with the most runs in away matches after 2015. | Treats `team1` as the home side, but `team1` is the home team in only 638 of the 899 matches (team2 in 225; 36 are at neutral venues). Also includes 2015. | JE Root, 5544; SPD Smith, 4203; BA Stokes, 3487 ... (10 rows) | JE Root, 5499; SPD Smith, 3388; BA Stokes, 3307 ... (10 rows) |

## 'after YYYY' includes YYYY (38)

| Q | Level | Question | Problem | Gold answer | Corrected answer |
|---:|---|---|---|---|---|
| 113 | Easy | How many matches did India win after 2010? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | 87 | 79 |
| 114 | Easy | Which team has the most wins after 2015? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | Australia, 68 | India, 60 |
| 115 | Easy | How many matches ended in a draw after 2015? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | 66 | 57 |
| 116 | Easy | Which team played the most matches after 2015? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | England, 152 | England, 137 |
| 119 | Easy | How many matches did Australia lose after 2015? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | 31 | 28 |
| 121 | Easy | How many matches were played after 2020? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | 242 | 220 |
| 123 | Easy | How many matches did England lose after 2015? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | 63 | 56 |
| 125 | Easy | How many matches ended by runs after 2015? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | 194 | 173 |
| 126 | Easy | Which team has the most losses after 2010? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | England, 82 | England, 79 |
| 127 | Easy | How many matches did Pakistan lose after 2010? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | 56 | 50 |
| 128 | Easy | Which team has the most draws after 2015? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | England, 23 | England, 21 |
| 132 | Easy | How many matches did New Zealand lose after 2015? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | 29 | 26 |
| 136 | Easy | How many matches ended by wickets after 2010? | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | 178 | 166 |
| 137 | Medium | List up to 10 players who scored the most runs in a single Test innings after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | PWA Mulder, 367; DA Warner, 335; HC Brook, 317 ... (10 rows) | PWA Mulder, 367; DA Warner, 335; HC Brook, 317 ... (10 rows) |
| 138 | Medium | List up to 10 bowlers with the best single-innings wicket haul after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | AY Patel, 10; KA Maharaj, 9; Yasir Shah, 8 ... (10 rows) | AY Patel, 10; KA Maharaj, 9; Yasir Shah, 8 ... (10 rows) |
| 139 | Medium | List up to 10 players with the highest number of fifties after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | JE Root, 59; BA Stokes, 37; SPD Smith, 35 ... (10 rows) | JE Root, 49; BA Stokes, 32; FDM Karunaratne, 31 ... (10 rows) |
| 141 | Medium | List up to 10 bowlers who have bowled the most overs after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | NM Lyon, 4344; R Ashwin, 3385; SCJ Broad, 3047 ... (10 rows) | NM Lyon, 3895; R Ashwin, 3005; RA Jadeja, 2661 ... (10 rows) |
| 142 | Easy | List up to 10 players with the most appearances in Test matches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | JE Root, 141; BA Stokes, 114; NM Lyon, 103 ... (10 rows) | JE Root, 127; BA Stokes, 100; NM Lyon, 90 ... (10 rows) |
| 144 | Medium | List up to 10 bowlers with the best strike rate (balls per wicket) after 2015. | Balls include wides and no-balls. The query adds a minimum of 21 wickets that the question doesn't state. Also includes 2015. | S Joseph, 34.76; MG Neser, 35.45; Kuldeep Yadav, 38.11 ... (10 rows) | S Joseph, 34.12; MG Neser, 35.36; Kuldeep Yadav, 38.07 ... (10 rows) |
| 145 | Medium | List up to 10 players with the most runs in winning matches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | JE Root, 6472; SPD Smith, 5556; KS Williamson, 4120 ... (10 rows) | JE Root, 5586; SPD Smith, 4527; V Kohli, 3786 ... (10 rows) |
| 146 | Medium | List up to 10 bowlers with the most wickets in winning matches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | R Ashwin, 293; NM Lyon, 282; MA Starc, 260 ... (10 rows) | R Ashwin, 255; NM Lyon, 250; MA Starc, 239 ... (10 rows) |
| 147 | Medium | List up to 10 players with the most runs in away matches after 2015. | Treats `team1` as the home side, but `team1` is the home team in only 638 of the 899 matches (team2 in 225; 36 are at neutral venues). Also includes 2015. | JE Root, 5544; SPD Smith, 4203; BA Stokes, 3487 ... (10 rows) | JE Root, 5499; SPD Smith, 3388; BA Stokes, 3307 ... (10 rows) |
| 148 | Medium | List up to 10 bowlers who have taken wickets in the most matches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | NM Lyon, 97; MA Starc, 89; SCJ Broad, 87 ... (10 rows) | NM Lyon, 85; MA Starc, 79; SCJ Broad, 74 ... (10 rows) |
| 149 | Medium | List up to 10 players with the most not-outs after 2015. | Also includes 2015. A non-striker run out counts as not out. | JM Anderson, 63; JR Hazlewood, 41; ST Gabriel, 31 ... (10 rows) | JM Anderson, 56; JR Hazlewood, 36; JJ Bumrah, 28 ... (10 rows) |
| 150 | Medium | List up to 10 players with the most runs in the fourth innings after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | JE Root, 1620; BA Stokes, 1019; BKG Mendis, 992 ... (10 rows) | JE Root, 1455; BA Stokes, 963; BKG Mendis, 946 ... (10 rows) |
| 151 | Easy | List the top 5 players with most runs in Test matches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | JE Root, 12211; SPD Smith, 8647; BA Stokes, 6937 ... (5 rows) | JE Root, 10826; SPD Smith, 7173; V Kohli, 6236 ... (5 rows) |
| 152 | Easy | List the top 5 wicket takers in Test matches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | NM Lyon, 433; R Ashwin, 418; MA Starc, 388 ... (5 rows) | NM Lyon, 385; R Ashwin, 356; MA Starc, 342 ... (5 rows) |
| 153 | Medium | List the top 5 players with most centuries after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | JE Root, 36; SPD Smith, 30; KS Williamson, 25 ... (5 rows) | JE Root, 33; SPD Smith, 24; KS Williamson, 20 ... (5 rows) |
| 154 | Medium | List the top 5 bowlers with most lbw dismissals after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | R Ashwin, 80; NM Lyon, 67; SCJ Broad, 63 ... (5 rows) | R Ashwin, 70; NM Lyon, 61; RA Jadeja, 58 ... (5 rows) |
| 155 | Medium | List the top 5 players with most catches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | JM Bairstow, 226; Q de Kock, 202; JE Root, 196 ... (5 rows) | JM Bairstow, 215; Q de Kock, 201; AT Carey, 186 ... (5 rows) |
| 156 | Easy | List the top 5 venues with most matches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | Galle International Stadium, 25; Sydney Cricket Ground, 12; Shere Bangla National Stadium, Mirpur, 12 ... (5 rows) | Galle International Stadium, 22; Shere Bangla National Stadium, Mirpur, 12; Sydney Cricket Ground, 11 ... (5 rows) |
| 157 | Easy | List the top 5 teams with most wins after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | Australia, 68; England, 66; India, 65 ... (5 rows) | India, 60; England, 60; Australia, 59 ... (5 rows) |
| 158 | Medium | List the top 5 players with most ducks after 2015. | Duck logic as in Q21 (Root '239 ducks'). Also includes 2015. | JE Root, 239; BA Stokes, 195; FDM Karunaratne, 158 ... (5 rows) | JJ Bumrah, 28; K Rabada, 21; SCJ Broad, 20 ... (5 rows) |
| 159 | Medium | List the top 5 bowlers with most maiden overs after 2015. | Maiden definition (as Q62). Also includes 2015. | NM Lyon, 799; JM Anderson, 797; SCJ Broad, 710 ... (5 rows) | JM Anderson, 747; NM Lyon, 747; SCJ Broad, 650 ... (5 rows) |
| 164 | Easy | List the top 5 teams with most matches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | England, 152; Australia, 119; India, 116 ... (5 rows) | England, 137; India, 107; Australia, 105 ... (5 rows) |
| 165 | Easy | List the top 5 cities with most matches after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | London, 31; Galle, 17; Wellington, 14 ... (5 rows) | London, 28; Galle, 17; Christchurch, 14 ... (5 rows) |
| 166 | Medium | List the top 5 players with most runs against Australia after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | JE Root, 2297; BA Stokes, 1467; CA Pujara, 1378 ... (5 rows) | JE Root, 1837; CA Pujara, 1378; BA Stokes, 1266 ... (5 rows) |
| 167 | Medium | List the top 5 bowlers with most wickets against India after 2015. | 'after YYYY' is coded as `start_date >= 'YYYY-01-01'`, which includes YYYY itself. Q168 uses YYYY+1, and 94% of the models' answers leave YYYY out. | NM Lyon, 89; PJ Cummins, 76; JM Anderson, 67 ... (5 rows) | NM Lyon, 85; PJ Cummins, 76; JM Anderson, 67 ... (5 rows) |

## 'in YYYY' uses the season, not the calendar year (12)

| Q | Level | Question | Problem | Gold answer | Corrected answer |
|---:|---|---|---|---|---|
| 11 | Medium | How many double centuries were scored in Test matches in 2023? | Uses `season = '2023'`, which misses Tests played in 2023 under the 2022/23 and 2023/24 seasons. | 6 | 9 |
| 118 | Easy | Which team won the most matches in 2019? | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | India, 7 | Australia, 8; India, 7; New Zealand, 4 |
| 124 | Easy | Which team has the most wins in 2021? | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | South Africa, 7 | India, 8; Pakistan, 7; England, 4 |
| 129 | Easy | How many matches were played in 2021? | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | 47 | 44 |
| 130 | Easy | Which team won the most matches in 2018? | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | England, 9 | England, 8; South Africa, 6; India, 6 |
| 131 | Easy | Which venue hosted the most matches in 2019? | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | Rawalpindi Cricket Stadium, 2 | Sir Vivian Richards Stadium, Antigua, 2; Seddon Park, 2; Lord's, 2 ... (4 rows) |
| 133 | Easy | Which team has the most wins in 2017? | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | South Africa, 9 | South Africa, 7; India, 7; Australia, 6 |
| 134 | Easy | How many matches were played in 2016? | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | 56 | 47 |
| 135 | Easy | Which team has the most wins in 2016? | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | India, 12 | India, 9; England, 6; Sri Lanka, 5 |
| 161 | Easy | List the top 5 players with highest total runs in 2020. | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | JE Root, 1018; KS Williamson, 639; KC Brathwaite, 617 ... (5 rows) | BA Stokes, 641; DP Sibley, 615; Z Crawley, 580 ... (5 rows) |
| 162 | Easy | List the top 5 bowlers with most wickets in 2020. | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | R Ashwin, 44; SCJ Broad, 32; JM Anderson, 30 ... (5 rows) | SCJ Broad, 38; TG Southee, 30; KA Jamieson, 25 ... (5 rows) |
| 163 | Easy | List the top 5 players with most runs in 2021. | 'in YYYY' is coded as `season LIKE 'YYYY%'`, which counts the YYYY/YY+1 season and misses Jan-Mar matches of the YYYY-1/YY season. The DK prompt says to use the year of `start_date`. | JE Root, 1272; FDM Karunaratne, 872; DP Conway, 767 ... (5 rows) | JE Root, 1708; RG Sharma, 906; FDM Karunaratne, 902 ... (5 rows) |

## Contradicts the domain-knowledge prompt (9)

| Q | Level | Question | Problem | Gold answer | Corrected answer |
|---:|---|---|---|---|---|
| 41 | Medium | Who has the highest average second innings score for England in Test matches? | Computes the mean score per innings, but the DK prompt defines a batter's average as runs / dismissals. No minimum number of innings. | JG Bethell, 70.17 | - |
| 55 | Medium | Who has the highest average first innings score for New Zealand in Test matches? | Mean score per innings, not runs / dismissals (as Q41). No minimum number of innings. | CL Cairns, 113.5 | - |
| 62 | Medium | How many maidens did Muttiah Muralitharan bowl in the 2000s? | A maiden here requires no extras at all. The DK prompt says byes and leg-byes still leave a maiden. | 367 | 391 |
| 66 | Hard | Which team has the highest run rate in the fourth innings of a Test match (min 10 matches)? | Run rate divides by all balls, including wides and no-balls. Q65 uses legal balls. | Australia, 4.05 | Australia, 4.1 |
| 72 | Medium | How many maidens did James Anderson bowl in the 2010s? | Maiden definition (as Q62). | 1015 | 1083 |
| 79 | Hard | Which team has the highest run rate in the second innings of a Test match (min 10 matches)? | Run rate counts wides and no-balls (as Q66). | Australia, 3.39 | Australia, 3.42 |
| 102 | Hard | Which team has the highest run rate in the first innings of a Test match (min 10 matches)? | Run rate counts wides and no-balls (as Q66). | England, 3.44 | England, 3.48 |
| 144 | Medium | List up to 10 bowlers with the best strike rate (balls per wicket) after 2015. | Balls include wides and no-balls. The query adds a minimum of 21 wickets that the question doesn't state. Also includes 2015. | S Joseph, 34.76; MG Neser, 35.45; Kuldeep Yadav, 38.11 ... (10 rows) | S Joseph, 34.12; MG Neser, 35.36; Kuldeep Yadav, 38.07 ... (10 rows) |
| 159 | Medium | List the top 5 bowlers with most maiden overs after 2015. | Maiden definition (as Q62). Also includes 2015. | NM Lyon, 799; JM Anderson, 797; SCJ Broad, 710 ... (5 rows) | JM Anderson, 747; NM Lyon, 747; SCJ Broad, 650 ... (5 rows) |

## Not answerable from this database (15)

| Q | Level | Question | Problem | Gold answer | Corrected answer |
|---:|---|---|---|---|---|
| 2 | Medium | List all players who have been 'Player of the Match' more than once in the Border-Gavaskar Trophy. | Only 7 of the 13 Australia-India series in the data are labelled 'Border-Gavaskar Trophy' (2003/04, 2004/05 and 2018/19 onwards are not). | SPD Smith, 2; MS Dhoni, 2; Z Khan, 2 ... (6 rows) | - |
| 5 | Hard | List the players who scored a century in their debut Test match. | Adds up a batter's runs over the whole match, not one innings. 'Debut' is the first match in the database, which starts in Dec 2001, so established players such as Langer and Kallis count as debutants. | MA Agarwal; JL Jonassen; HD Rutherford ... (95 rows) | - |
| 19 | Hard | How many times did a player score a century in each of their first two Test matches? | Counts a 'century' over the whole match, not one innings. The first two Tests are the first two in the database (data starts Dec 2001). | 15 | - |
| 22 | Hard | Who was the non-striker during the largest partnership of the 2004 series between India and Pakistan? | Groups the partnership by ordered (striker, non-striker) pair, which splits each partnership in two. 'The non-striker' of a partnership is not well defined. Only 1 of the 3 Tests in that series is in the data. | R Dravid | - |
| 31 | Hard | List the players who have won 'Player of the Match' in their very first Test. | Debut = first match in the database (Dec 2001 onwards), so it lists Langer, Kallis, Chanderpaul and Flintoff. | A Flintoff; JL Langer; JH Kallis ... (49 rows) | - |
| 44 | Hard | List the players who have taken a wicket with their very first ball in Test cricket. | Uses `over_number = 1` (the second over) and any over-1 ball of the debut match, not the bowler's first ball. Debut = first match in the database. | NW Bracken; TL Moreki | - |
| 46 | Hard | Who was the non-striker when Sachin Tendulkar was dismissed for 0 in his last Test match? | False premise: Tendulkar made 74 in his last Test. The gold returns the non-striker at that dismissal. | CA Pujara | - |
| 80 | Medium | Who was the leading wicket-taker for India in the 2004 series against Pakistan? | Only 1 of the 3 Tests in the 2004 India-Pakistan series is in the data. | L Balaji, 7 | - |
| 84 | Hard | Who was the bowler when Sachin Tendulkar scored his first Test century? | Tendulkar's first Test century (1990) is before the data starts. The running total also lacks `ORDER BY`. | JN Gillespie | - |
| 85 | Easy | How many wickets did Anil Kumble take at the Feroz Shah Kotla, Delhi? | Only one of Kumble's Tests at the Kotla is in the data. | 3 | - |
| 88 | Medium | Who was the player of the series in the 2004 India-Pakistan series? | There is no player-of-the-series field. The gold takes the most player-of-the-match awards, tied at 1. Only 1 of the 3 Tests is in the data. | R Dravid, 1 | - |
| 93 | Medium | Who was the leading wicket-taker for England in the 2004 series against the West Indies? | There were two England-West Indies series in 2004. The data has 2 of the 4 home Tests. Harmison and Giles tie on 10 wickets. | SJ Harmison, 10 | - |
| 97 | Medium | Who was the player of the series in the 2004 India-Pakistan series in Pakistan? | No player-of-the-series field (as Q88). | R Dravid, 1 | - |
| 104 | Hard | Who was the bowler when Sachin Tendulkar scored his first Test run? | Tendulkar's first Test run (1989) is before the data starts. | A Flintoff | - |
| 110 | Medium | Who was the player of the series in the 2008 Border-Gavaskar Trophy? | No player-of-the-series field (as Q88). The gold row is one of several players on 1 award. | VVS Laxman, 1 | - |

## Arbitrary row from a tie (15)

| Q | Level | Question | Problem | Gold answer | Corrected answer |
|---:|---|---|---|---|---|
| 45 | Medium | Which team has the most wins against Australia in Australia? | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | South Africa, 7 | tied: South Africa, 7; India, 7; England, 7 |
| 50 | Medium | Which team has the best win percentage in Test matches played in Pakistan? | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | England, 50.0 | tied: England, 50.0; Bangladesh, 50.0; Pakistan, 37.14 |
| 53 | Medium | Which bowler has dismissed Brian Lara the most times in Test matches? | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | MM Patel, 3 | tied: MM Patel, 3; A Nel, 3; SK Warne, 2 |
| 57 | Medium | Which team has the most wins against India in India? | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | South Africa, 6 | tied: South Africa, 6; England, 6; Australia, 5 |
| 93 | Medium | Who was the leading wicket-taker for England in the 2004 series against the West Indies? | There were two England-West Indies series in 2004. The data has 2 of the 4 home Tests. Harmison and Giles tie on 10 wickets. | SJ Harmison, 10 | tied: SJ Harmison, 10; AF Giles, 10; MJ Hoggard, 8 |
| 110 | Medium | Who was the player of the series in the 2008 Border-Gavaskar Trophy? | No player-of-the-series field (as Q88). The gold row is one of several players on 1 award. | VVS Laxman, 1 | tied: VVS Laxman, 1; Z Khan, 1; MS Dhoni, 1 |
| 118 | Easy | Which team won the most matches in 2019? | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | India, 7 | tied: India, 7; Australia, 7; England, 6 |
| 131 | Easy | Which venue hosted the most matches in 2019? | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | Rawalpindi Cricket Stadium, 2 | tied: Rawalpindi Cricket Stadium, 2; Lord's, 2; Harare Sports Club, 2 |
| 138 | Medium | List up to 10 bowlers with the best single-innings wicket haul after 2015. | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | AY Patel, 10; KA Maharaj, 9; Yasir Shah, 8 ... (10 rows) | tied: NM Lyon, 8; D Bishoo, 8; Nauman Ali, 8 |
| 139 | Medium | List up to 10 players with the highest number of fifties after 2015. | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | JE Root, 59; BA Stokes, 37; SPD Smith, 35 ... (10 rows) | tied: T Bavuma, 26; UT Khawaja, 26; M Labuschagne, 25 |
| 140 | Medium | List up to 10 players who have taken the most catches in a single innings. | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | J Da Silva, 7; MV Boucher, 6; AB de Villiers, 6 ... (10 rows) | tied: AT Carey, 6; MS Dhoni, 6; Q de Kock, 6 |
| 149 | Medium | List up to 10 players with the most not-outs after 2015. | Also includes 2015. A non-striker run out counts as not out. | JM Anderson, 63; JR Hazlewood, 41; ST Gabriel, 31 ... (10 rows) | tied: TA Boult, 24; KAJ Roach, 24; JE Root, 22 |
| 150 | Medium | List up to 10 players with the most runs in the fourth innings after 2015. | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | JE Root, 1620; BA Stokes, 1019; BKG Mendis, 992 ... (10 rows) | tied: DA Warner, 767; Babar Azam, 767; AD Mathews, 750 |
| 162 | Easy | List the top 5 bowlers with most wickets in 2020. | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | R Ashwin, 44; SCJ Broad, 32; JM Anderson, 30 ... (5 rows) | tied: KA Jamieson, 27; AR Patel, 27; DM Bess, 25 |
| 165 | Easy | List the top 5 cities with most matches after 2015. | The `LIMIT` cut-off falls inside a tie, so which tied row the gold returns is arbitrary. | London, 31; Galle, 17; Wellington, 14 ... (5 rows) | tied: Dhaka, 13; Colombo, 13; Bulawayo, 11 |

## Ambiguous question (4)

| Q | Level | Question | Problem | Gold answer | Corrected answer |
|---:|---|---|---|---|---|
| 32 | Hard | Which team has the highest run rate in the first 10 overs of a Test innings? | Averages the per-innings run rates, but the question could mean the overall rate. With no minimum, ICC World XI (1 match) wins. | ICC World XI, 3.65 | - |
| 65 | Hard | Which team has the highest run rate in the third innings of a Test match (min 10 matches)? | Averages the per-match run rates. Most models compute the overall rate. The question doesn't say which. | Australia, 3.53 | - |
| 107 | Medium | List the umpires who have officiated in most matches involving Australia. | 'The umpires who have officiated in most matches' - the gold returns a top 5. | Aleem Dar, 58; M Erasmus, 32; HDPK Dharmasena, 31 ... (5 rows) | - |
| 143 | Medium | List up to 10 players with the highest average runs per innings (min 10 innings). | Includes women's Tests (Shafali Verma and Mandhana in the top 10), although the other questions read as men's Tests. | BC Lara, 65.68; L Vincent, 59.0; Shafali Verma, 56.7 ... (10 rows) | - |