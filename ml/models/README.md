# Shipped models

The models the app loads. The Docker image copies `ml/`, so on the server they sit at
`/srv/ml/models/...`. Retrain with the commands in `docs/manual-work.md` and copy the output here.

| Folder | Setting | Trained on | Held-out result |
|---|---|---|---|
| `hook_scorer/` | `HOOK_SCORER_PATH=/srv/ml/models/hook_scorer` | 2,112 hooks from 55 consenting creators | Spearman 0.015 (95% CI -0.027 to 0.061): no measurable signal. See `report.json` |
| `comments/` | `COMMENT_MODEL_PATH=/srv/ml/models/comments/char_ngram.joblib` | 4,000 comments labelled by LLMs (Nemotron and Claude) | Macro F1 0.514 (0.468 to 0.560) against LLM labels, not human labels. See `report.json` |

Neither file holds training text: the hook scorer uses hashed character patterns, and the
comment model uses hashed character n-grams (a test checks this). Training data stays in `data/`.
