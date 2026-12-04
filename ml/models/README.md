# Shipped models

The models the app loads. The Docker image copies `ml/`, so on the server they sit at
`/srv/ml/models/...`. Retrain with the commands in `docs/manual-work.md` and copy the output here.

| Folder | Setting | Trained on | Held-out result |
|---|---|---|---|
| `hook_scorer/` | `HOOK_SCORER_PATH=/srv/ml/models/hook_scorer` | 2,112 hooks from 55 consenting creators | Spearman 0.015 (95% CI -0.027 to 0.061): no measurable signal. See `report.json` |
| `comments/` | `COMMENT_MODEL_PATH=/srv/ml/models/comments` | 4,000 comments, all labelled by Claude from the guideline (Nemotron/Claude agreement on 2,250: 86.4%, kappa 0.70) | Character n-grams + MiniLM: accuracy 78.2%, macro F1 0.563 (0.503 to 0.619), against LLM labels, not human labels. Letters only: 73.1%, 0.536. See `report.json` |

Neither file holds training text: the hook scorer uses hashed character patterns, and the
comment model uses hashed character n-grams (a test checks this). Training data stays in `data/`.

The comment model also needs the MiniLM encoder (about 120 MB, over GitHub's file limit). The
worker downloads it once from a pinned revision into `/srv/models` (the `nlp_models` volume), so
the main worker is built with `--group nlp`. The first comment sync after a deploy takes longer.
