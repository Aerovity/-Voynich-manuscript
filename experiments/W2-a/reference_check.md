# W2-a reference check (FIT split only)

Provenance: git 282e591124c894e0efd0d515430f3f9f752056d4, seed 408, FIT 111 pages / 19432 tokens / 25 bifolios. Hashes in reference_check.json.

Published = Rozanova & Temerev (whole manuscript). `pub` = their conventions rebuilt from FIT `Locus.raw` (paragraph loci, `<->` joins tokens, `{..}` deleted, first alternative; three cleaners A/B/C as in experiments/W1-b/reference_profile.md section 2). `canP` / `canAll` = our canonical tokens, composite view, paragraph loci / all loci.

Corpus sizes on FIT: {'pub_B_tokens': 17060, 'pub_C_tokens': 16381, 'pub_C_lines': 2038, 'pub_A_lines': 1966, 'canon_all_tokens': 19432, 'canon_P_tokens': 17532}. Published: {'corpus_b_tokens': 34175, 'corpus_c_tokens': 32747, 'corpus_a_lines': 3880}.

Intervals: [b] bifolio bootstrap percentile 95% (with replacement); [j] bifolio delete-one jackknife, point +/- 1.96 SE (used where the bootstrap is biased, see below).

| statistic | published | pub (ours) | rel. diff | canP | canAll | verdict |
|---|---|---|---|---|---|---|
| h1 | 3.980 | 3.976 [3.942, 3.993]b | -0.1% | 3.996 [3.964, 4.012]b | not run (timeout) |  |
| h2 | 2.690 | 2.705 [2.583, 2.768]b | +0.5% | 2.726 [2.600, 2.791]b | not run (timeout) |  |
| order share | 0.79% | 0.53% [-0.19%, 1.24%]j | -39.6% | 0.44% [-0.20%, 1.08%]j | not run (timeout) |  |
| edge coupling (bits) | 0.197 | 0.187 [0.173, 0.222]b | -5.0% | 0.182 [0.170, 0.220]b | not run (timeout) |  |
| hapax share | 69.70% | 70.63% [68.82%, 72.45%]j | +1.3% | 70.08% [68.78%, 71.38%]j | not run (timeout) |  |

## Sample-size check with language corpora

Same statistic on Latin / Italian `norm.txt`, 5 windows, wrapped to FIT line lengths; n_fit = 16381 tokens (our corpus C), n_pub = 32747 (published corpus C).

| corpus | hapax @ n_fit | hapax @ n_pub | ratio | order share @ n_fit | @ n_pub | ratio |
|---|---|---|---|---|---|---|
| Latin | 63.11% | 60.54% | 1.043 | 4.21% | 4.85% | 0.870 |
| Italian | 58.50% | 54.85% | 1.067 | 6.12% | 8.12% | 0.754 |

15% rule: h1 -0.1%, h2 +0.5%, edge -5.0% within; order share -40% and hapax +1.3% (see size check). Internality bootstrap stage timed out; exploratory point values (published conventions, FIT): uncertain 0.480 (n 1,241) vs 0.494, certain 0.044 (n 13,325) vs 0.029 (abs diff 0.015; relative diff meaningless near zero). Bootstrap bias: with-replacement bifolio bootstrap is biased for hapax/order share; jackknife [j] used for those.
