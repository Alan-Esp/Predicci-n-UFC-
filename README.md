# UFC AI Fight Predictor

An educational Streamlit app that uses Machine Learning (scikit-learn) to estimate each fighter's
probability of winning a hypothetical UFC matchup, and explains which factors influenced the estimate.

> Machine Learning learns from historical data, identifies patterns, and uses those patterns to
> estimate the probability of future outcomes.

**This is an educational demonstration, not a betting system.** Probabilities are estimates, not
guaranteed outcomes.

Status: under development. See `DEVELOPMENT_PLAN.md`. Full instructions arrive in Stage 8.

## Setup (Windows, Python 3.12)

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python -m pip install -e .
.venv\Scripts\python -m pytest
```

## Data source

Historical fight data: [Greco1899/scrape_ufc_stats](https://github.com/Greco1899/scrape_ufc_stats),
scraped from ufcstats.com. Raw data is downloaded from a pinned commit and is not redistributed in
this repository.
