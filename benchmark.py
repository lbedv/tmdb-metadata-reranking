import time
from statistics import median

import streamlit as st
from scipy.stats import spearmanr

from tmdb import search_movies, fetch_all_details, build_dataframe
from rerank import rerank

QUERY = "Space"
GENRES = ["Science Fiction"]
KEYWORDS = ["space"]
TARGET_RUNTIME = 120
REPEATS = 5

PROFILES = {
    "Only Rating": {"rating": 10, "recency": 0, "runtime": 0, "genre": 0, "keyword": 0},
    "Only Recency": {"rating": 0, "recency": 10, "runtime": 0, "genre": 0, "keyword": 0},
    "Balanced": {"rating": 5, "recency": 3, "runtime": 2, "genre": 4, "keyword": 2},
}


def timed(func):
    """Return the function result and its duration in seconds."""
    start = time.perf_counter()
    result = func()
    return result, time.perf_counter() - start


def load(pages):
    """Search, fetch details and build the DataFrame."""
    movies = search_movies(QUERY, pages=pages)
    return build_dataframe(fetch_all_details(movies))


def score(df, weights):
    return rerank(df, weights, GENRES, KEYWORDS, TARGET_RUNTIME)


# Timing: median of several runs, each cold run starts with an empty cache.
for pages in [1, 2]:
    cold, cached, local = [], [], []
    for _ in range(REPEATS):
        st.cache_data.clear()
        df, t = timed(lambda: load(pages))
        cold.append(t)
        _, t = timed(lambda: load(pages))
        cached.append(t)

    score(df, PROFILES["Balanced"])  # warm-up run, not measured
    for _ in range(REPEATS):
        _, t = timed(lambda: score(df, PROFILES["Balanced"]))
        local.append(t)

    print(f"Pages={pages} (N={len(df)}): API={median(cold):.3f}s, "
          f"Cache={median(cached) * 1000:.2f}ms, Rerank={median(local) * 1000:.2f}ms")

# Ranking: uses the N=40 DataFrame from the last timing run.
df["orig_rank"] = range(1, len(df) + 1)
for name, weights in PROFILES.items():
    res = score(df, weights)
    rho, _ = spearmanr(res["orig_rank"], range(1, len(res) + 1))
    changed = sum(1 for i, r in enumerate(res["orig_rank"].head(5), 1) if r != i)
    print(f"{name}: Spearman rho = {rho:.2f}, changed Top-5 positions = {changed}/5")