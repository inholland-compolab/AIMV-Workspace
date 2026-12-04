"""Central configuration: the approach registry + device + results table.

Every "approach" from the article is a KEY here. The experiments notebook
flips one key at a time, retrains, and records the outcome — so students
see exactly what each choice changes.
"""
import torch

# ---------------------------------------------------------------- device ----
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# ------------------------------------------------------- approach registry ---
# Each entry lists the variants the experiments notebook will compare.
# The FIRST variant is the article's (or the corrected) optimal choice.
APPROACHES = {
    # §4 data handling
    "labels":     ["class_index", "one_hot"],        # corrected first: CE wants indices
    "data_mode":  ["dataloader", "pre_materialized"],# article materializes big tensors
    # §5 architecture
    "batchnorm":  [True, False],
    "softmax":    ["raw_logits", "in_model"],        # corrected first: no Softmax layer
    # §7 optimization
    "optimizer":  ["adam_001", "adam_003", "sgd_01"],
    "scheduler":  ["linearLR", "none"],
    # §8 training budget
    "data_size":  ["subset_5k", "full_60k"],
    "epochs":     10,
}

# --------------------------------------------- results comparison table ------
# record_result() appends here; viz.results_table() renders it at the end
# of the experiments notebook.
RESULTS = []

_COLUMNS = ["experiment", "labels", "softmax", "batchnorm", "optimizer",
            "scheduler", "data_size", "epochs", "train_acc", "cv_acc",
            "test_acc", "train_time_s", "notes"]


def record_result(experiment: str, cfg: dict, metrics: dict,
                  notes: str = "") -> None:
    """Append one experiment outcome to the shared results table.

    cfg     : dict with the approach keys used (missing keys -> "default")
    metrics : dict with train_acc / cv_acc / test_acc / train_time_s
    """
    row = {"experiment": experiment}
    for key in ("labels", "softmax", "batchnorm", "optimizer", "scheduler",
                "data_size", "epochs"):
        row[key] = cfg.get(key, "default")
    for key in ("train_acc", "cv_acc", "test_acc", "train_time_s"):
        row[key] = metrics.get(key)
    row["notes"] = notes
    RESULTS.append(row)


def results_columns() -> list:
    return list(_COLUMNS)
